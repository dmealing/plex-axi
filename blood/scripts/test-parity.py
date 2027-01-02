#!/usr/bin/env python3
"""Compare the Blood plex-axi binary byte-for-byte against the Python tool.

Starts a local stand-in HTTP server on 127.0.0.1 wrapping `tests/conftest.py`'s
`FakePlex` (no live Plex server, no real tokens), runs both the Python tool and
the Blood binary against it, and checks:

1. Live parity cases (`parity_cases.LIVE_PARITY_CASES`):
   - byte-for-byte stdout, stderr, and exit status
   - HTTP requests: same paths and query parameters, in no larger number
2. Golden files (`tests/golden/*.txt`) belonging to reading commands:
   - byte-for-byte match against the committed golden text and exit status
3. Left-out commands (`parity_cases.REFUSAL_CASES`):
   - refused with non-zero exit, `code: UNSUPPORTED`, and zero HTTP requests
4. Token hygiene:
   - token never appears in stdout, stderr, or `--debug` output
5. Optional `--self-test`:
   - proves the comparison catches a 1-byte difference
"""

from __future__ import annotations

import argparse
import http.server
import os
import pathlib
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
from typing import Any

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "tests"))
sys.path.insert(0, str(REPO_ROOT / "blood" / "scripts"))

import parity_cases  # noqa: E402

import conftest  # noqa: E402
import test_golden  # noqa: E402


def _make_fake(mode: str) -> conftest.FakePlex:
    if mode in ("default", "refused"):
        return conftest.FakePlex()
    if mode == "empty_lib":
        fake = conftest.FakePlex()
        fake.tables.artists.clear()
        fake.tables.albums.clear()
        fake.tables.tracks.clear()
        fake.tables.artist_by_key.clear()
        fake.tables.album_by_key.clear()
        fake.tables.by_key = {m["key"]: ("movie", m) for m in fake.tables.movies}
        fake.playlists.clear()
        fake._empty_tags = True
        fake._empty_sessions = True
        return fake
    if mode == "empty_pl":
        fake = conftest.FakePlex()
        for pl in fake.playlists:
            if pl["id"] == 501:
                pl["items"] = []
                pl["leafCount"] = 0
        return fake
    if mode == "spartan":
        return conftest.FakePlex(spartan=True)
    if mode == "date_only":
        return conftest.FakePlex(fields=conftest.DATE_ONLY_FIELDS)
    if mode == "no_album_year":
        return conftest.FakePlex(fields=_without_fields("album.year"))
    if mode == "no_track_rating":
        return conftest.FakePlex(fields=_without_fields("track.userRating"))
    if mode == "no_genre_filter":
        fake = conftest.FakePlex()
        fake.filters = {
            **fake.filters,
            "artist": [f for f in fake.filters["artist"] if f[0] != "genre"],
        }
        return fake
    if mode == "no_greater_than":
        fake = conftest.FakePlex()
        fake._rewrites = [('<Operator key="&gt;&gt;=" title="is greater than"/>', "")]
        return fake
    if mode == "accented":
        fake = conftest.FakePlex()
        fake._rewrites = [
            ('title="Jazz"', 'title="Électronique"'),
            (f'title="{conftest.MUSIC_SECTION_TITLE}"', 'title="Éxample Music"'),
        ]
        return fake
    if mode == "ungrouping":
        return conftest.FakePlex(groupable=False)
    if mode == "no_analysis":
        return conftest.FakePlex(analysis=False)
    if mode == "multi_section":
        return conftest.FakePlex(music_sections=2)
    if mode == "no_music":
        fake = conftest.FakePlex()
        fake._no_music_section = True
        return fake
    if mode == "perf_ignored":
        return conftest.FakePlex(performer_field="ignored")
    if mode == "wrong_token":
        return conftest.FakePlex(token="other-valid-token-00000")
    if mode == "expired_token":
        fake = conftest.FakePlex(token="other-valid-token-00000")
        fake._expired_token = True
        return fake
    if mode in ("fault_503", "fault_404", "fault_empty", "fault_html", "api_empty", "timeout"):
        fake = conftest.FakePlex()
        fake._special_mode = mode
        return fake
    raise ValueError(f"unknown server mode: {mode}")


def _without_fields(field: str) -> dict[str, list]:
    return {
        libtype: [f for f in fields if f[0] != field]
        for libtype, fields in conftest.SECTION_FIELDS.items()
    }


class StandInServer:
    """One local HTTP server on 127.0.0.1 backed by `conftest.FakePlex`."""

    def __init__(self, mode: str) -> None:
        self.mode = mode
        self.fake = _make_fake(mode)
        self.recorded: list[dict[str, Any]] = []
        self._lock = threading.Lock()
        self._httpd: http.server.ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None
        self.port: int = 0

    def __enter__(self) -> StandInServer:
        if self.mode == "refused":
            # Grab an ephemeral port and immediately close it so connects fail with ECONNREFUSED.
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.bind(("127.0.0.1", 0))
                self.port = s.getsockname()[1]
            return self

        outer = self

        class Handler(http.server.BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, format: str, *args: Any) -> None:
                return

            def do_GET(self) -> None:
                self._dispatch("GET")

            def do_POST(self) -> None:
                self._dispatch("POST")

            def do_PUT(self) -> None:
                self._dispatch("PUT")

            def do_DELETE(self) -> None:
                self._dispatch("DELETE")

            def _dispatch(self, method: str) -> None:
                parts = urllib.parse.urlsplit(self.path)
                pairs = list(urllib.parse.parse_qsl(parts.query, keep_blank_values=True))
                query = dict(pairs)
                headers = dict(self.headers.items())

                with outer._lock:
                    outer.recorded.append(
                        {
                            "method": method,
                            "path": parts.path,
                            "pairs": pairs,
                            "query": query,
                        }
                    )

                special = getattr(outer.fake, "_special_mode", "")
                if special == "timeout":
                    time.sleep(1.2)
                if special == "fault_503":
                    self._send(503, "Service Unavailable")
                    return
                if special == "fault_404" and parts.path in ("/", ""):
                    self._send(404, "Not Found")
                    return
                if special == "fault_empty" and parts.path in ("/", ""):
                    self._send(200, "")
                    return
                if special == "fault_html" and parts.path in ("/", ""):
                    self._send(200, "<!DOCTYPE html><html><body>Not Plex</body></html>")
                    return
                if special == "api_empty" and parts.path == "/empty/path":
                    self._send(200, "")
                    return

                if getattr(outer.fake, "_expired_token", False):
                    self._send(401, '<Response code="1001" status="Token expired"/>')
                    return

                if getattr(outer.fake, "_empty_tags", False) and parts.path.startswith(
                    f"/library/sections/{conftest.MUSIC_SECTION_KEY}/"
                ):
                    tail = parts.path[len(f"/library/sections/{conftest.MUSIC_SECTION_KEY}/") :]
                    if tail in (
                        "artist/genre",
                        "artist/style",
                        "artist/mood",
                        "track/mood",
                        "album/mood",
                    ):
                        self._send(200, conftest._container("", size=0))
                        return

                if (
                    getattr(outer.fake, "_empty_sessions", False)
                    and parts.path == "/status/sessions"
                ):
                    self._send(200, conftest._container("", size=0))
                    return

                if (
                    getattr(outer.fake, "_no_music_section", False)
                    and parts.path.rstrip("/") == "/library/sections"
                ):
                    entry = (
                        f'<Directory key="{conftest.VIDEO_SECTION_KEY}" type="movie" '
                        f'title="{conftest.VIDEO_SECTION_TITLE}" agent="tv.plex.agents.movie" '
                        'scanner="Plex Movie" uuid="00000000-0000-0000-0000-000000000001"/>'
                    )
                    self._send(200, conftest._container(entry, size=1))
                    return

                try:
                    body = outer.fake.handle(
                        parts.path, query, headers, method=method, pairs=pairs, host="127.0.0.1"
                    )
                    for old, new in getattr(outer.fake, "_rewrites", ()):
                        body = body.replace(old, new)
                    self._send(200, body)
                except conftest.PlexRefusal as refusal:
                    self._send(refusal.status, refusal.text)

            def _send(self, status: int, body: str) -> None:
                data = body.encode("utf-8")
                try:
                    self.send_response(status)
                    self.send_header("Content-Type", "application/xml; charset=utf-8")
                    self.send_header("Content-Length", str(len(data)))
                    self.send_header("Connection", "close")
                    self.end_headers()
                    if data:
                        self.wfile.write(data)
                except (BrokenPipeError, ConnectionResetError):
                    pass

        self._httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self._httpd.daemon_threads = True
        self.port = self._httpd.server_address[1]
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)
        self._thread.start()
        return self

    def reset_requests(self) -> list[dict[str, Any]]:
        with self._lock:
            out = list(self.recorded)
            self.recorded.clear()
            return out

    def __exit__(self, *exc: Any) -> None:
        if self._httpd is not None:
            self._httpd.shutdown()
            self._httpd.server_close()
            self._httpd = None


#: `--debug` runs: (id, server mode, argv, text marking the Python trace lines Blood must print too).
HYGIENE_CHECKS: tuple[tuple[str, str, tuple[str, ...], str], ...] = (
    ("hygiene:debug-normal", "default", ("--debug", "search", "--artist", "Example Artist"), ""),
    (
        "hygiene:debug-wrong-token",
        "wrong_token",
        ("--debug", "search", "--artist", "Example Artist"),
        "",
    ),
    ("hygiene:api-myplex-account", "default", ("--debug", "api", "/myplex/account"), ""),
    (
        "hygiene:debug-search-filters",
        "default",
        ("--debug", "search", "--artist", "Example Artist", "--rated-min", "4", "--genre", "Jazz"),
        "search key:",
    ),
    (
        "hygiene:debug-api-query",
        "default",
        ("--debug", "api", "/library/sections/3/all", "--query", "type=10"),
        "GET /library/sections/3/all query=",
    ),
)


def _collapse_home(path: pathlib.Path) -> str:
    text = str(path.resolve())
    home = os.path.expanduser("~")
    if home and text.startswith(home):
        return "~" + text[len(home) :]
    return text


def _run_tool(
    binary: pathlib.Path,
    argv: tuple[str, ...],
    env: dict[str, str],
    cwd: str,
) -> tuple[bytes, bytes, int]:
    proc = subprocess.run(
        [str(binary), *argv],
        cwd=cwd,
        env=env,
        capture_output=True,
        check=False,
        timeout=30,
    )
    return proc.stdout, proc.stderr, proc.returncode


def _norm_bin(raw: bytes, exe_str: str) -> tuple[bytes, bool]:
    needle = exe_str.encode("utf-8")
    found = needle in raw
    return raw.replace(needle, b"<bin>"), found


def _req_sig(req: dict[str, Any]) -> tuple[str, str, tuple[tuple[str, str], ...]]:
    return (req["method"], req["path"], tuple(req["pairs"]))


def _is_plexapi_discovery(sig: tuple[str, str, tuple[tuple[str, str], ...]]) -> bool:
    method, path, _pairs = sig
    if method != "GET":
        return False
    if path.rstrip("/") == "/library":
        return True
    return path.endswith("/collections") and path.startswith("/library/sections/")


def _compare_requests(
    py_reqs: list[dict[str, Any]], blood_reqs: list[dict[str, Any]]
) -> str | None:
    if len(blood_reqs) > len(py_reqs):
        return f"request count exceeded Python: blood={len(blood_reqs)} > python={len(py_reqs)}"

    py_sigs = [_req_sig(r) for r in py_reqs]
    blood_sigs = [_req_sig(r) for r in blood_reqs]
    py_set = set(py_sigs)

    for sig in blood_sigs:
        if sig not in py_set:
            return f"unexpected Blood request not sent by Python: {sig!r} (python={py_sigs!r})"

    blood_set = set(blood_sigs)
    for sig in py_sigs:
        if _is_plexapi_discovery(sig):
            continue
        if sig not in blood_set:
            return f"missing semantic request sent by Python: {sig!r} (blood={blood_sigs!r})"

    return None


def _env_for(
    mode: str, url: str, state_dir: str, extra: dict[str, str] | None = None
) -> dict[str, str]:
    base = {
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "HOME": os.environ.get("HOME", "/tmp"),
        "XDG_STATE_HOME": state_dir,
        "TZ": "UTC",
    }
    if mode == "configured":
        base["PLEX_URL"] = url
        base["PLEX_TOKEN"] = conftest.TOKEN
    elif mode == "unconfigured":
        pass
    elif mode == "url-only":
        base["PLEX_URL"] = url
    elif mode == "bad-url":
        base["PLEX_URL"] = "ftp://plex.example.com"
        base["PLEX_TOKEN"] = conftest.TOKEN
    elif mode == "bad-token":
        base["PLEX_URL"] = url
        base["PLEX_TOKEN"] = "two words"
    if extra:
        base.update(extra)
    return base


def compare_pair(
    py_bin: pathlib.Path,
    blood_bin: pathlib.Path,
    case: parity_cases.ParityCase,
    url: str,
    state_dir: str,
    cwd: str,
    server: StandInServer,
    *,
    corrupt_blood_stdout: bool = False,
) -> tuple[bool, str]:
    env = _env_for(case.env_mode, url, state_dir, case.extra_env)

    server.reset_requests()
    py_out, py_err, py_rc = _run_tool(py_bin, case.argv, env, cwd)
    py_reqs = server.reset_requests()

    blood_out, blood_err, blood_rc = _run_tool(blood_bin, case.argv, env, cwd)
    blood_reqs = server.reset_requests()

    if corrupt_blood_stdout:
        blood_out = blood_out + b"X"

    cmp_py_out, cmp_blood_out = py_out, blood_out
    if case.normalize_bin:
        py_exe = _collapse_home(py_bin)
        blood_exe = _collapse_home(blood_bin)
        cmp_py_out, py_had = _norm_bin(py_out, py_exe)
        cmp_blood_out, blood_had = _norm_bin(blood_out, blood_exe)
        if py_had and not blood_had:
            return False, f"Blood did not print its own executable path {blood_exe!r}"

    if (cmp_blood_out, blood_err, blood_rc) != (cmp_py_out, py_err, py_rc):
        return (
            False,
            f"output mismatch: py=(rc={py_rc}, out={len(py_out)}B, err={len(py_err)}B) "
            f"blood=(rc={blood_rc}, out={len(blood_out)}B, err={len(blood_err)}B)\n"
            f"--- python stdout ---\n{cmp_py_out.decode('utf-8', 'replace')}\n"
            f"--- blood stdout ---\n{cmp_blood_out.decode('utf-8', 'replace')}\n"
            f"--- python stderr ---\n{py_err.decode('utf-8', 'replace')}\n"
            f"--- blood stderr ---\n{blood_err.decode('utf-8', 'replace')}",
        )

    if case.check_requests:
        req_err = _compare_requests(py_reqs, blood_reqs)
        if req_err is not None:
            return False, req_err

    return True, f"ok (py_reqs={len(py_reqs)}, blood_reqs={len(blood_reqs)})"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("blood_bin", help="Path to built Blood plex-axi binary")
    parser.add_argument(
        "--python-bin",
        default=str(REPO_ROOT / ".venv" / "bin" / "plex-axi"),
        help="Path to Python plex-axi binary",
    )
    parser.add_argument(
        "--self-test",
        action="store_true",
        help="Inject a 1-byte difference on the first case and assert the comparison fails",
    )
    parser.add_argument(
        "--list-cases",
        action="store_true",
        help="Print the complete case list and totals without running",
    )
    parser.add_argument("--filter", default="", help="Only run cases containing this substring")
    args = parser.parse_args()

    reading_goldens = [
        (env_name, argv, test_golden._slug(env_name, argv))
        for env_name, argv in test_golden.CASES
        if parity_cases.is_reading_golden(env_name, argv)
    ]

    if args.list_cases:
        print(f"Live parity cases: {len(parity_cases.LIVE_PARITY_CASES)}")
        for c in parity_cases.LIVE_PARITY_CASES:
            print(f"  live:{c.id} [{c.server_mode}/{c.env_mode}] {list(c.argv)}")
        print(f"Golden reading cases: {len(reading_goldens)}")
        for env_name, argv, slug in reading_goldens:
            print(f"  golden:{slug} [{env_name}] {list(argv)}")
        print(f"Refusal cases: {len(parity_cases.REFUSAL_CASES)}")
        for r in parity_cases.REFUSAL_CASES:
            print(f"  refuse:{r.id} {list(r.argv)}")
        print(f"Token hygiene cases: {len(HYGIENE_CHECKS)}")
        for hid, *_ in HYGIENE_CHECKS:
            print(f"  {hid}")
        total = (
            len(parity_cases.LIVE_PARITY_CASES)
            + len(reading_goldens)
            + len(parity_cases.REFUSAL_CASES)
            + len(HYGIENE_CHECKS)
        )
        print(f"TOTAL: {total}")
        return 0

    py_bin = pathlib.Path(args.python_bin).resolve()
    blood_bin = pathlib.Path(args.blood_bin).resolve()
    if not py_bin.is_file():
        print(f"Python plex-axi not found: {py_bin}", file=sys.stderr)
        return 2
    if not blood_bin.is_file():
        print(f"Blood plex-axi not found: {blood_bin}", file=sys.stderr)
        return 2

    if args.self_test:
        with (
            tempfile.TemporaryDirectory(prefix="plex-parity-selftest-") as tmp,
            StandInServer("default") as srv,
        ):
            url = f"http://127.0.0.1:{srv.port}"
            ok, detail = compare_pair(
                py_bin,
                blood_bin,
                parity_cases.LIVE_PARITY_CASES[0],
                url,
                tmp,
                tmp,
                srv,
                corrupt_blood_stdout=True,
            )
            if ok:
                print("SELF-TEST FAILED: corrupted output was not caught!", file=sys.stderr)
                return 1
            print(
                f"self-test passed: comparison caught injected 1-byte mismatch ({detail.splitlines()[0]})"
            )
            return 0

    passed = 0
    failed: list[tuple[str, str]] = []

    with tempfile.TemporaryDirectory(prefix="plex-parity-") as tmp:
        # 1. Live parity cases grouped by server_mode so each stand-in server is spun up once.
        by_mode: dict[str, list[parity_cases.ParityCase]] = {}
        for c in parity_cases.LIVE_PARITY_CASES:
            if args.filter and args.filter not in f"live:{c.id}":
                continue
            by_mode.setdefault(c.server_mode, []).append(c)

        for mode, cases in by_mode.items():
            with StandInServer(mode) as srv:
                url = f"http://127.0.0.1:{srv.port}"
                for c in cases:
                    ok, detail = compare_pair(py_bin, blood_bin, c, url, tmp, tmp, srv)
                    if ok:
                        passed += 1
                    else:
                        failed.append((f"live:{c.id}", detail))

        # 2. Reading-command golden files from tests/golden/
        with StandInServer("default") as srv:
            url = f"http://127.0.0.1:{srv.port}"
            for env_name, argv, slug in reading_goldens:
                if args.filter and args.filter not in f"golden:{slug}":
                    continue
                golden_path = test_golden.GOLDEN / f"{slug}.txt"
                expected_text = golden_path.read_text(encoding="utf-8")
                for old, new in parity_cases.GOLDEN_DEVIATIONS.get(argv, ()):
                    assert old in expected_text, f"stale golden deviation for {argv}"
                    expected_text = expected_text.replace(old, new)
                env_map = {
                    "default": "configured",
                    "unconfigured": "unconfigured",
                    "url-only": "url-only",
                    "bad-url": "bad-url",
                    "bad-token": "bad-token",
                }[env_name]
                env = _env_for(env_map, url, tmp)
                out, err, rc = _run_tool(blood_bin, argv, env, tmp)
                command = " ".join(
                    ["plex-axi", *(repr(w) if " " in w or not w else w for w in argv)]
                )
                actual = f"$ {command}\nenvironment: {env_name}\nexit: {rc}\n\n{out.decode('utf-8', 'replace')}"
                if err != b"" or actual != expected_text:
                    failed.append(
                        (
                            f"golden:{slug}",
                            f"golden mismatch (err={err!r})\n--- expected ---\n{expected_text}\n--- actual ---\n{actual}",
                        )
                    )
                else:
                    passed += 1

        # 3. Left-out refusal cases
        with StandInServer("default") as srv:
            url = f"http://127.0.0.1:{srv.port}"
            env = _env_for("configured", url, tmp)
            for r in parity_cases.REFUSAL_CASES:
                if args.filter and args.filter not in f"refuse:{r.id}":
                    continue
                srv.reset_requests()
                out, err, rc = _run_tool(blood_bin, r.argv, env, tmp)
                reqs = srv.reset_requests()
                text = out.decode("utf-8", "replace")
                if rc == 0 or err != b"" or f"code: {r.expect_code}" not in text or len(reqs) != 0:
                    failed.append(
                        (
                            f"refuse:{r.id}",
                            f"expected refusal (rc!=0, empty stderr, code={r.expect_code}, 0 reqs), "
                            f"got rc={rc}, reqs={len(reqs)}, err={err!r}, out={text!r}",
                        )
                    )
                else:
                    passed += 1

        # 4. Token hygiene cases
        for hid, mode, argv, traced in HYGIENE_CHECKS:
            if args.filter and args.filter not in hid:
                continue
            with StandInServer(mode) as srv:
                url = f"http://127.0.0.1:{srv.port}"
                env = _env_for("configured", url, tmp)
                out, err, _rc = _run_tool(blood_bin, argv, env, tmp)
                combined = out.decode("utf-8", "replace") + "\n" + err.decode("utf-8", "replace")
                wanted: list[str] = []
                if traced:
                    py_err = _run_tool(py_bin, argv, env, tmp)[1].decode("utf-8", "replace")
                    wanted = [line for line in py_err.splitlines() if traced in line]
                    assert wanted, f"Python printed no {traced!r} line for {hid}"
                lines = err.decode("utf-8", "replace").splitlines()
                missing = [line for line in wanted if line not in lines]
                leaked = [
                    name
                    for name, secret in (
                        ("TOKEN", conftest.TOKEN),
                        ("ACCOUNT_TOKEN", conftest.ACCOUNT_TOKEN),
                    )
                    if secret in combined
                ]
                if leaked or missing or not err:
                    failed.append(
                        (
                            hid,
                            f"token hygiene failed: leaked={leaked}, missing={missing}, stderr_empty={not err}",
                        )
                    )
                else:
                    passed += 1

    total = passed + len(failed)
    if failed:
        print(f"FAIL: {passed}/{total} passed, {len(failed)} failed:", file=sys.stderr)
        for cid, msg in failed[:15]:
            print(f"\n[{cid}]\n{msg}", file=sys.stderr)
        if len(failed) > 15:
            print(f"\n... and {len(failed) - 15} more failures", file=sys.stderr)
        return 1

    print(f"PASS: {passed}/{total} cases matched byte-for-byte")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
