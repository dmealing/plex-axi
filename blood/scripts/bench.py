#!/usr/bin/env python3
"""Measure Blood plex-axi beside Python plex-axi: start time, peak RSS, and disk size."""

from __future__ import annotations

import importlib.metadata
import importlib.util
import os
import pathlib
import shutil
import statistics
import subprocess
import sys
import tempfile
import time

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "blood" / "scripts"))
sys.path.insert(0, str(REPO_ROOT / "tests"))

import conftest  # noqa: E402


def _load_test_parity():
    spec = importlib.util.spec_from_file_location(
        "test_parity", REPO_ROOT / "blood" / "scripts" / "test-parity.py"
    )
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


test_parity = _load_test_parity()


def _run_wall_ms(
    binary: pathlib.Path,
    argv: list[str],
    env: dict[str, str],
    cwd: str,
) -> tuple[float, int]:
    """Run one subprocess directly and return (wall_ms, returncode)."""
    t0 = time.perf_counter()
    proc = subprocess.run(
        [str(binary), *argv],
        cwd=cwd,
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
    )
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    return elapsed_ms, proc.returncode


def _run_peak_rss_kib(
    binary: pathlib.Path,
    argv: list[str],
    env: dict[str, str],
    cwd: str,
) -> tuple[int, int]:
    """Measure true peak RSS via /usr/bin/time (avoids inheriting Python parent RSS on fork)."""
    proc = subprocess.run(
        ["/usr/bin/time", "-f", "%M", str(binary), *argv],
        cwd=cwd,
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        check=False,
    )
    rss_line = proc.stderr.decode("utf-8", "replace").strip().splitlines()[-1]
    return int(rss_line), proc.returncode


def _dir_bytes(path: pathlib.Path) -> int:
    total = 0
    for root, _dirs, files in os.walk(path):
        for name in files:
            fp = pathlib.Path(root) / name
            if not fp.is_symlink():
                total += fp.stat().st_size
    return total


def _runtime_python_bytes(venv_dir: pathlib.Path) -> tuple[int, list[str]]:
    """Sum bytes of plex-axi source plus its installed runtime dependency distributions."""
    site_pkgs = next(venv_dir.glob("lib/python*/site-packages"))
    runtime_dists = [
        "plex-axi",
        "plexapi",
        "axi-toolkit",
        "requests",
        "urllib3",
        "certifi",
        "charset-normalizer",
        "idna",
    ]
    total = _dir_bytes(REPO_ROOT / "src" / "plex_axi")
    seen_files: set[pathlib.Path] = set()
    found: list[str] = []
    for dist_name in runtime_dists:
        try:
            dist = importlib.metadata.distribution(dist_name)
        except importlib.metadata.PackageNotFoundError:
            continue
        found.append(f"{dist.metadata['Name']}=={dist.version}")
        if dist_name == "plex-axi":
            continue
        for rel in dist.files or ():
            fp = (site_pkgs / rel).resolve()
            if (
                fp.is_file()
                and fp not in seen_files
                and str(fp).startswith(str(site_pkgs.resolve()))
            ):
                seen_files.add(fp)
                total += fp.stat().st_size
    return total, found


def main() -> int:
    if len(sys.argv) != 2:
        print(f"usage: {sys.argv[0]} <path-to-blood-plex-axi>", file=sys.stderr)
        return 2

    blood_bin = pathlib.Path(sys.argv[1]).resolve()
    py_bin = (REPO_ROOT / ".venv" / "bin" / "plex-axi").resolve()
    runs = 10

    load_before = os.getloadavg()
    cpus = os.cpu_count() or 0

    with tempfile.TemporaryDirectory(prefix="plex-bench-") as tmp:
        # Standalone isolation check: copy single Blood binary to an empty dir.
        iso_dir = pathlib.Path(tmp) / "isolated"
        iso_dir.mkdir()
        iso_bin = iso_dir / "plex-axi"
        shutil.copy2(blood_bin, iso_bin)
        assert list(iso_dir.iterdir()) == [iso_bin]
        iso_proc = subprocess.run(
            [str(iso_bin), "--version"],
            cwd=str(iso_dir),
            env={},
            capture_output=True,
            check=False,
        )
        py_version = subprocess.run(
            [str(py_bin), "--version"], capture_output=True, check=True
        ).stdout.strip()
        assert iso_proc.returncode == 0 and iso_proc.stdout.strip() == py_version, (
            f"isolated check failed: rc={iso_proc.returncode} out={iso_proc.stdout!r}"
        )

        with test_parity.StandInServer("default") as srv:
            url = f"http://127.0.0.1:{srv.port}"
            env = {
                "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
                "HOME": os.environ.get("HOME", "/tmp"),
                "XDG_STATE_HOME": tmp,
                "TZ": "UTC",
                "PLEX_URL": url,
                "PLEX_TOKEN": conftest.TOKEN,
            }

            results: dict[str, dict[str, list[float]]] = {}
            for label, binary in (("python", py_bin), ("blood", iso_bin)):
                for case_name, argv in (
                    ("help", ["--help"]),
                    ("search", ["search", "--artist", "Example Artist"]),
                ):
                    times: list[float] = []
                    rss_kib: list[float] = []
                    for _ in range(runs):
                        ms, rc = _run_wall_ms(binary, argv, env, tmp)
                        assert rc == 0, f"{label} {case_name} failed with rc={rc}"
                        times.append(ms)
                    for _ in range(runs):
                        rss, rc = _run_peak_rss_kib(binary, argv, env, tmp)
                        assert rc == 0, f"{label} {case_name} rss failed with rc={rc}"
                        rss_kib.append(float(rss))
                    results[f"{label}:{case_name}"] = {"ms": times, "rss_kib": rss_kib}

    load_after = os.getloadavg()
    blood_bytes = blood_bin.stat().st_size
    py_runtime_bytes, py_dists = _runtime_python_bytes(REPO_ROOT / ".venv")
    py_venv_bytes = _dir_bytes(REPO_ROOT / ".venv")

    print(
        f"Host: {cpus} CPUs, load average before={load_before[0]:.2f}/{load_before[1]:.2f}/{load_before[2]:.2f}, after={load_after[0]:.2f}/{load_after[1]:.2f}/{load_after[2]:.2f}"
    )
    print(f"Standalone binary check: ok ({iso_bin.name} in empty dir with empty env)")
    print()
    for key in ("python:help", "blood:help", "python:search", "blood:search"):
        ms = results[key]["ms"]
        rss = results[key]["rss_kib"]
        print(
            f"{key:14s}  median={statistics.median(ms):7.2f} ms "
            f"(min={min(ms):.2f}, max={max(ms):.2f})  "
            f"peak_rss_median={statistics.median(rss) / 1024.0:6.2f} MiB"
        )
    print()
    print(
        f"Blood single binary:         {blood_bytes:,} bytes ({blood_bytes / (1024 * 1024):.2f} MiB)"
    )
    print(
        f"Python + runtime packages:   {py_runtime_bytes:,} bytes ({py_runtime_bytes / (1024 * 1024):.2f} MiB) [{', '.join(py_dists)}]"
    )
    print(
        f"Python full .venv (incl dev):{py_venv_bytes:,} bytes ({py_venv_bytes / (1024 * 1024):.2f} MiB)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
