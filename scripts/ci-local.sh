#!/usr/bin/env bash
# Local CI — every check `.github/workflows/ci.yml` runs, runnable without GitHub.
#
# The no-mistakes gate calls it (see `.no-mistakes.yaml`), a developer can run
# it before pushing, and `ci.yml` calls it one section per job, so the checks
# are the same locally and on GitHub.
#
# Sections, in the order a bare run executes them:
#
#   leakcheck  scripts/leakcheck.py --demo, then the scan of every tracked file
#   commits    scripts/commitcheck.py --demo, then --since-release with
#              --pull-requests require, or auto with no GitHub token (see below)
#   lint       ruff check . && ruff format --check .
#   test       pytest, once, on the interpreter that built .venv
#   skill      plex-axi skill --check
#   model      metaobjects verify --codegen and --templates, then the capture report
#   bloodlint  blood/: blood check plex_axi and blood lint plex_axi (pinned v0.0.30)
#   bloodtest  blood/: blood test plex_axi, build plex-axi, and byte-for-byte Python parity
#
# Usage:
#   scripts/ci-local.sh                        # every section
#   scripts/ci-local.sh --only lint            # one section; repeat --only for more
#   scripts/ci-local.sh --matrix               # also run pytest on every MATRIX_PYTHONS
#   scripts/ci-local.sh --help
#
# THE TEST MATRIX DECISION. `test` runs the suite once, on the interpreter that
# built .venv. That is what the gate runs, because it is the cost every change
# pays. The supported range (3.10 through 3.14; `requires-python = ">=3.10"` in
# pyproject.toml, held to the ci.yml matrix by tests/test_python_floor.py) is
# checked on demand with `--matrix`, which builds a throwaway `uv` venv per
# version and runs pytest in each. `--matrix` needs `uv` on PATH and fails if it
# is missing, because a matrix that silently ran nothing reads like one that
# passed. Override the versions with MATRIX_PYTHONS="3.10 3.12".
#
# THE TOKEN. `commits` reads pull request bodies from GitHub, because a body can
# replace a commit message outright (AGENTS.md, "Releasing"). The token comes
# from GITHUB_TOKEN, then GH_TOKEN, then `gh auth token`. When none can be
# obtained the --since-release audit still runs, over every git-side message,
# under --pull-requests auto: only the pull-request-body half is skipped, the
# SKIP line says so, and commitcheck prints its own NOT-consulted note beside
# the verdict.
#
# NODE. tests/test_commit_message.py compares the Python transcription of the
# commit grammar with the vendored upstream parser, and skips that comparison
# where `node` is absent. ci.yml installs node; a local run enforces the
# agreement only where `node` is on PATH.
#
# THE MODEL TOOLCHAIN. `model` proves the committed generated files are what
# metaobjects/ and the shared generators in axi-toolkit emit. The toolchain needs a newer Python than this
# package's floor, so it runs under `uvx --python 3.12` and never touches .venv;
# like `--matrix`, it fails without `uv` on PATH rather than passing unrun.
#
# NOT COVERED. hygiene.yml's pull request title and body leak scan
# (`leakcheck.py --pull-request N`) has no local home: the text it scans exists
# only on GitHub, after the pull request is opened.
#
# The environment is .venv, built by scripts/dev-setup.sh when it is missing,
# and every tool is called as .venv/bin/<tool> — never off PATH, for the reason
# AGENTS.md gives under "Continuous integration".
#
# To reuse this shape elsewhere: each section is one function named `sec_<name>`
# and one entry in SECTIONS. Nothing else needs to change.
set -uo pipefail

self=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/$(basename "${BASH_SOURCE[0]}")
root=$(dirname "$self")/..
cd "$root" || exit 1

SECTIONS=(leakcheck commits lint test skill model bloodlint bloodtest)
METAOBJECTS=${METAOBJECTS:-"metaobjects==1.3.0"}
AXI_TOOLKIT=${AXI_TOOLKIT:-"axi-toolkit[metagen]==1.0.1"}
MATRIX_PYTHONS=${MATRIX_PYTHONS:-"3.10 3.11 3.12 3.13 3.14"}

usage() { sed -n '2,/^set -uo/p' "$self" | sed '$d; s/^# \{0,1\}//'; }

only=()
matrix=0
while [ $# -gt 0 ]; do
  case $1 in
    --only)
      [ $# -ge 2 ] || { echo "ci-local: --only needs a section: ${SECTIONS[*]}" >&2; exit 2; }
      case " ${SECTIONS[*]} " in
        *" $2 "*) only+=("$2") ;;
        *) echo "ci-local: unknown section '$2'; sections: ${SECTIONS[*]}" >&2; exit 2 ;;
      esac
      shift 2 ;;
    --matrix) matrix=1; shift ;;
    -h | --help) usage; exit 0 ;;
    *) echo "ci-local: unknown argument '$1'; see --help" >&2; exit 2 ;;
  esac
done
[ ${#only[@]} -gt 0 ] || only=("${SECTIONS[@]}")

ensure_venv() {
  if [ ! -x .venv/bin/plex-axi ]; then
    scripts/dev-setup.sh
  fi
}

sec_leakcheck() {
  python3 scripts/leakcheck.py --demo
  python3 scripts/leakcheck.py
}

sec_commits() {
  python3 scripts/commitcheck.py --demo
  # Ask commitcheck's own resolver whether a token exists, so the order it
  # tries them in is written once.
  if python3 -c 'import sys; sys.path.insert(0, "scripts"); import commitcheck; sys.exit(not commitcheck.github_token())'; then
    python3 scripts/commitcheck.py --since-release --pull-requests require
  else
    echo "SKIP: pull request bodies not consulted: no GitHub token (GITHUB_TOKEN, GH_TOKEN, gh auth token)"
    python3 scripts/commitcheck.py --since-release --pull-requests auto
  fi
}

sec_lint() {
  ensure_venv
  .venv/bin/ruff check .
  .venv/bin/ruff format --check .
}

sec_test() {
  ensure_venv
  .venv/bin/pytest
  [ "$matrix" -eq 1 ] || return 0
  command -v uv >/dev/null 2>&1 || { echo "ci-local: --matrix needs uv on PATH" >&2; return 1; }
  local v
  # Not local: the EXIT trap fires after this function has returned.
  matrix_tmp=$(mktemp -d)
  trap 'rm -rf "$matrix_tmp"' EXIT
  for v in $MATRIX_PYTHONS; do
    echo "--- pytest on Python $v"
    uv venv --quiet --python "$v" "$matrix_tmp/py$v"
    # A regular install, not an editable one: the venv is thrown away on exit.
    uv pip install --quiet --python "$matrix_tmp/py$v/bin/python" ".[dev]"
    "$matrix_tmp/py$v/bin/pytest"
  done
}

sec_skill() {
  ensure_venv
  # THIS checkout's command table, which is why it is the venv's plex-axi and
  # not PATH's.
  # With both gates unset: the committed skill is the base installation's, and a
  # shell that happens to export the playback gate renders a different one.
  env -u PLEX_AXI_ALLOW_PLAYBACK -u PLEX_AXI_ALLOW_WRITES .venv/bin/plex-axi skill --check
}

sec_model() {
  command -v uvx >/dev/null 2>&1 || { echo "ci-local: model needs uv on PATH" >&2; return 1; }
  mo=(uvx --quiet --python 3.12 --from "$METAOBJECTS" --with "$AXI_TOOLKIT" metaobjects verify)
  "${mo[@]}" --codegen
  # No template.* nodes today, so this passes trivially and starts checking when one is added.
  "${mo[@]}" --templates
  # Not run: --db is unsupported in the Python port (exit 2) and this project has no database.
  echo "model: --db skipped (unsupported in the Python port; no database); no requirements ledger"
  # Both directions of the capture check, in words; pytest runs the failing one.
  python3 tests/plexmodel/capture_contract.py
}

# THE BLOOD IMPLEMENTATION. blood/ holds the read-only Blood port beside the
# Python package, pinned to Blood v0.0.30 in blood/TOOLCHAIN and to a commit of
# dmealing/axi-toolkit in blood/package.blood. Nothing is installed system-wide
# or in $HOME: blood/scripts/fetch-toolchain.sh verifies SHA-256 and unpacks
# into git-ignored blood/.toolchain/, and throwaway binaries go under
# $DEV_SCRATCH (or $TMPDIR) and are removed when the section ends.
sec_bloodlint() {
  cd "$root/blood" || return 1
  ./scripts/fetch-toolchain.sh
  ./scripts/blood.sh check plex_axi
  ./scripts/blood.sh lint plex_axi
}

sec_bloodtest() {
  ensure_venv
  cd "$root/blood" || return 1
  ./scripts/fetch-toolchain.sh
  ./scripts/blood.sh test plex_axi
  # Not local, for the reason the comment under sec_test gives.
  blood_tmp=$(mktemp -d "${DEV_SCRATCH:-${TMPDIR:-/tmp}}/plex-blood.XXXXXX")
  trap 'rm -rf "$blood_tmp"' EXIT
  ./scripts/blood.sh build plex_axi.main -o "$blood_tmp/plex-axi"
  "$root/.venv/bin/python" ./scripts/test-parity.py --self-test "$blood_tmp/plex-axi"
  "$root/.venv/bin/python" ./scripts/test-parity.py "$blood_tmp/plex-axi"
}

# Each section runs in its own subshell under `set -e`, so its first failing
# command ends that section and not the run. The subshell must not sit in an
# `if` condition: bash ignores `set -e` there, and a section would run on past
# its own failure and report the last command's status. The same holds for the
# left side of `||`, which is why the status is read on the next line.
failed=()
for s in "${only[@]}"; do
  printf '\n========== %s ==========\n' "$s"
  (set -e; "sec_$s")
  rc=$?
  if [ "$rc" -eq 0 ]; then
    echo "PASS: $s"
  else
    echo "FAIL: $s" >&2
    failed+=("$s")
  fi
done

echo
if [ ${#failed[@]} -gt 0 ]; then
  echo "ci-local: FAILED: ${failed[*]}" >&2
  exit 1
fi
echo "ci-local: passed: ${only[*]}"
