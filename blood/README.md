# plex-axi (Blood)

A Blood implementation of the read-only surface of `plex-axi`, built beside the Python
package on the pinned Blood toolkit in `dmealing/axi-toolkit` so the two can be compared
command by command.

**Use the Python tool.** The Python package at the repository root stays the supported tool
and the only one that is packaged or published. Nothing in `blood/` is published.

## Toolchain and build

Pinned to Blood `v0.0.30` in [`TOOLCHAIN`](TOOLCHAIN) with the same published SHA-256
checksums (and LLVM/Clang `19.1.7` fallback) as `axi-toolkit`, and pinned in
[`package.blood`](package.blood) / [`package.lock`](package.lock) to `dmealing/axi-toolkit`
commit `da4adebd8b6c2122af0a22dfd6657b6269380d46`. Nothing is installed system-wide, in
`$HOME`, or on `PATH`: `./scripts/fetch-toolchain.sh` verifies SHA-256 and unpacks into
git-ignored `blood/.toolchain/`, and `./scripts/blood.sh` keeps caches under
`$DEV_SCRATCH` (or `$TMPDIR`) with `BLOOD_JOBS=8`.

From `blood/`:

```sh
./scripts/fetch-toolchain.sh
./scripts/blood.sh check plex_axi
./scripts/blood.sh lint plex_axi
./scripts/blood.sh test plex_axi
./scripts/blood.sh build plex_axi.main -o "${DEV_SCRATCH:-/tmp}/plex-axi"
```

Run the parity harness against the repository's `.venv` Python tool (from the repository
root, after `scripts/dev-setup.sh`):

```sh
scripts/ci-local.sh --only bloodlint --only bloodtest
```

## Comparison with the Python tool

### Byte-for-byte parity

**265 / 265 cases passed, 0 failed.** Every reading command (`home`, `search`, `pick`,
`genres`, `moods`, `styles`, `track`, `album`, `artist`, `similar`, `recent`, `playlist`
`list`/`show`, `sessions`, `api`, `doctor`, `context`) is run beside the Python tool
against a single `127.0.0.1` stand-in server serving the repository's existing test
fixtures (`tests/conftest.py`, `tests/support.py`), comparing stdout, stderr, exit status,
and HTTP request paths and queries (with Blood making no more requests than Python). Two
things are allowed to differ:

- Where a document names the tool's own executable, each tool's path is replaced with the
  same placeholder before comparing.
- Python's `plexapi` discovery requests, `/library` and a section's `/collections`, are the
  only requests Blood may omit.

The cases:

- **170 live parity cases:** normal calls, empty results, `--json`, `--human`, bad flags,
  not-found lookups, server capability variants (`spartan`, `date_only`, `ungrouping`,
  `no_analysis`, `multi_section`, `no_music`, `perf_ignored`), unadvertised filter fields and
  operators, absolute dates in non-UTC time zones, non-ASCII case folding, and connection errors
  (wrong token, expired token, refused connection, timeout, 503, 404 on `/`, empty 200,
  HTML 200).
- **77 reading-command golden files** from `tests/golden/`. One sentence of `context --help`
  is replaced in the expected text, because Blood leaves `context end` out.
- **13 refusal cases** for left-out commands and flags.
- **5 token-hygiene cases** asserting the token never appears in stdout, stderr, or
  `--debug` logs. Two also require the Python tool's search key and `api` request lines to
  appear in Blood's `--debug` output.

`blood/scripts/test-parity.py --self-test` verifies that a 1-byte difference on stdout
fails the comparison.

### Start time, memory and disk size

Measured with `blood/scripts/bench.py` (median of 10 runs; peak RSS via `/usr/bin/time -f %M`;
single standalone binary verified in an empty directory with an empty environment).
Measured on a busy 32-CPU host (load average `36.73 / 29.11 / 27.38` before,
`34.53 / 28.89 / 27.32` after):

| Metric | Python (`plex-axi`) | Blood (`plex-axi`) |
| --- | --- | --- |
| `--help` wall time (median of 10; min–max) | 158.64 ms (145.06–182.62) | 0.62 ms (0.56–1.18) |
| `search` wall time vs stand-in server (median of 10; min–max) | 144.01 ms (124.14–199.70) | 4.39 ms (3.56–5.40) |
| Peak RSS (`--help`) | 29.98 MiB | 2.77 MiB |
| Peak RSS (`search`) | 30.04 MiB | 2.75 MiB |
| Size on disk | 5.32 MiB runtime packages (58.46 MiB full `.venv`, excl. Python binary) | 1.46 MiB (1,530,992 bytes, single binary) |

The Python runtime-package total (5,577,809 bytes) sums the installed distributions
`plex-axi`, `PlexAPI`, `axi-toolkit`, `requests`, `urllib3`, `certifi`,
`charset-normalizer`, and `idna`, excluding the system Python interpreter.

## What is left out

Each of the following is refused cleanly with `code: UNSUPPORTED` (exit 2) before opening
any connection, except `play` and `clients`:

- **Writes:** `rate`, and `playlist create`, `playlist add`, `playlist remove`, `playlist delete`.
- **Machine setup and skill generation:** `setup` (`hooks`, `status`, `remove`) and `skill`.
- **Session-end capture:** `context end`. It is refused before anything is read from stdin.
- **Playback:** `play` and `clients`. Blood has no playback gate, so with or without
  `PLEX_AXI_ALLOW_PLAYBACK=true` each answers `code: OUT_OF_SCOPE` (exit 2), as the Python
  tool does with the gate unset, and opens no connection.
- **User switching (`--user`):** resolving a username to another account's server token
  requires an HTTPS round-trip to `plex.tv` with an admin token, and Blood's makers mark
  their pure-Blood TLS unaudited. The Blood binary therefore wires `tls.Disabled` and
  refuses `--user`.

## What Blood made harder (notes on v0.0.30)

- **Package target required on `check` / `lint` / `test`:** running bare `blood check`
  without naming `plex_axi` also checks inline `test` blocks inside the fetched
  `axi_toolkit` dependency (`src/proc.blood`), which fails `[access] rejected
  service_wiring` under v0.0.30. Passing the package target (`blood check plex_axi`,
  `blood lint plex_axi`, `blood test plex_axi`) works cleanly without touching
  `axi-toolkit`.
- **No standalone formatter:** v0.0.30 has `blood check` and `blood lint` but no
  `blood fmt`, so `bloodlint` runs type-checking and linting only.
- **HTTP client defaults for local Plex servers:** `http.Client.Live` rejects plain
  `http://` and private/loopback addresses by default, so `main.blood` wires
  `http.ClientFetch` with `ClientFetchConfig { allow_http: true, allow_private_ips: true }`
  and `tls.Disabled`.
- **Cache and store placement:** `blood` rejects `BLOOD_CACHE_DIR` inside a git checkout
  and requires `0700` permissions, while `blood pkg` rejects the global `--db` flag; the
  wrapper script handles both.
- **Ownership around loops and working directory:** moving out of a mutable struct field
  in a `for ... in move` loop requires `std.mem.take(mut field)`, returning borrowed `str`
  slices across `Option ??` triggers `view_escapes`, and `std.sys.cwd()` requires FFI
  (`std.sys.FsSys`) whereas `std.sys.Fs.resolve(".")` works without FFI.
- **Re-implementing `plexapi`'s implicit metadata:** Python's `plexapi` appends hidden
  built-in filter fields and sort keys to a music section's advertised metadata and
  auto-fetches `includeMeta=1` on the first section query; matching `doctor`, `recent`,
  and sort validation byte-for-byte required reproducing those rules explicitly in
  `blood/src/music.blood`.
