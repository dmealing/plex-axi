#!/usr/bin/env bash
# Fetch and verify the pinned Blood toolchain (and Clang >= 18 when not already
# present on PATH) into blood/.toolchain/, never touching $HOME, PATH, or system dirs.
set -euo pipefail

script_dir=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
blood_dir=$(cd "$script_dir/.." && pwd)
toolchain_dir="$blood_dir/.toolchain"
pin_file="$blood_dir/TOOLCHAIN"

# shellcheck source=../TOOLCHAIN
. "$pin_file"

die() { echo "fetch-toolchain: $*" >&2; exit 1; }

sha256_of() {
  if command -v sha256sum >/dev/null 2>&1; then
    sha256sum "$1" | awk '{print tolower($1)}'
  elif command -v shasum >/dev/null 2>&1; then
    shasum -a 256 "$1" | awk '{print tolower($1)}'
  else
    die "neither sha256sum nor shasum is available"
  fi
}

verify_sha256() {
  local file=$1 expected=$2 actual
  actual=$(sha256_of "$file")
  if [ "$actual" != "$expected" ]; then
    die "SHA-256 mismatch for $(basename "$file"): expected $expected, got $actual"
  fi
}

detect_host() {
  case "$(uname -sm)" in
    "Linux x86_64") echo "linux-x86_64" ;;
    "Linux aarch64") echo "linux-arm64" ;;
    "Darwin arm64") echo "macos-arm64" ;;
    *) die "unsupported host platform: $(uname -sm)" ;;
  esac
}

clang_major() {
  local cc=$1 line
  [ -x "$cc" ] || return 1
  line=$("$cc" --version 2>/dev/null | head -n 1 || true)
  printf '%s\n' "$line" | sed -nE 's/.*clang version ([0-9]+)\..*/\1/p'
}

find_system_clang() {
  local cand path maj
  if [ -n "${BLOOD_CC:-}" ]; then
    maj=$(clang_major "$BLOOD_CC" || true)
    if [ -n "$maj" ] && [ "$maj" -ge "$LLVM_MIN_MAJOR" ]; then
      echo "$BLOOD_CC"
      return 0
    fi
  fi
  for cand in clang clang-20 clang-19 clang-18; do
    if path=$(command -v "$cand" 2>/dev/null); then
      maj=$(clang_major "$path" || true)
      if [ -n "$maj" ] && [ "$maj" -ge "$LLVM_MIN_MAJOR" ]; then
        echo "$path"
        return 0
      fi
    fi
  done
  return 1
}

fetch_blood() {
  local host expected_sha archive url dest tmp
  host=$(detect_host)
  case "$host" in
    linux-x86_64) expected_sha=$BLOOD_LINUX_X86_64_SHA256 ;;
    linux-arm64) expected_sha=$BLOOD_LINUX_ARM64_SHA256 ;;
    macos-arm64) expected_sha=$BLOOD_MACOS_ARM64_SHA256 ;;
  esac

  dest="$toolchain_dir/blood-$BLOOD_VERSION"
  if [ -x "$dest/blood" ] && [ -s "$dest/std-store/sysroot.k2" ]; then
    return 0
  fi

  mkdir -p "$toolchain_dir"
  tmp=$(mktemp -d "$toolchain_dir/.tmp-blood.XXXXXX")
  trap 'if [ -d "${tmp:-}/install/std-store" ]; then find "$tmp/install/std-store" -type d -exec chmod u+w {} + 2>/dev/null || true; fi; rm -rf "${tmp:-}"' RETURN

  archive="blood-${BLOOD_VERSION}-${host}.tar.gz"
  url="https://github.com/anomalyco/blood/releases/download/v${BLOOD_VERSION}/${archive}"
  echo "fetch-toolchain: downloading $archive ..." >&2
  curl -fsSL --retry 3 --proto '=https' --tlsv1.2 "$url" -o "$tmp/$archive"
  verify_sha256 "$tmp/$archive" "$expected_sha"

  # Reject traversal or absolute paths before unpacking.
  if tar -tzf "$tmp/$archive" | grep -Eq '(^/|(^|/)\.\.(/|$))'; then
    die "refusing archive with unsafe path: $archive"
  fi

  mkdir -m 0755 "$tmp/install"
  tar -xzf "$tmp/$archive" -C "$tmp/install"
  chmod go-w "$tmp/install"
  [ -x "$tmp/install/blood" ] && [ -s "$tmp/install/std-store/sysroot.k2" ] ||
    die "archive did not contain expected blood binary and std-store/sysroot.k2"

  rm -rf "$dest"
  mv "$tmp/install" "$dest"
}

fetch_clang() {
  local sys_cc dest tmp url topdir
  if sys_cc=$(find_system_clang); then
    echo "fetch-toolchain: using existing Clang: $sys_cc" >&2
    return 0
  fi

  dest="$toolchain_dir/llvm-$LLVM_VERSION"
  if [ -x "$dest/bin/clang" ]; then
    return 0
  fi

  if [ "$(detect_host)" != "linux-x86_64" ]; then
    die "no Clang >= $LLVM_MIN_MAJOR found on PATH and automatic LLVM fallback is configured for linux-x86_64 only; set BLOOD_CC"
  fi

  mkdir -p "$toolchain_dir"
  tmp=$(mktemp -d "$toolchain_dir/.tmp-llvm.XXXXXX")
  trap 'rm -rf "${tmp:-}"' RETURN

  url="https://github.com/llvm/llvm-project/releases/download/llvmorg-${LLVM_VERSION}/${LLVM_LINUX_X86_64_ASSET}"
  echo "fetch-toolchain: downloading $LLVM_LINUX_X86_64_ASSET (no system Clang >= $LLVM_MIN_MAJOR found) ..." >&2
  curl -fsSL --retry 3 --proto '=https' --tlsv1.2 "$url" -o "$tmp/$LLVM_LINUX_X86_64_ASSET"
  verify_sha256 "$tmp/$LLVM_LINUX_X86_64_ASSET" "$LLVM_LINUX_X86_64_SHA256"

  topdir="${LLVM_LINUX_X86_64_ASSET%.tar.xz}"
  mkdir -p "$tmp/install"
  # Extract clang, lld, basic binutils, headers, and runtime/shared libraries only.
  tar -xJf "$tmp/$LLVM_LINUX_X86_64_ASSET" -C "$tmp/install" --strip-components=1 --wildcards \
    "$topdir/bin/clang*" \
    "$topdir/bin/*lld*" \
    "$topdir/bin/llvm-ar" \
    "$topdir/bin/llvm-ranlib" \
    "$topdir/bin/llvm-nm" \
    "$topdir/bin/llvm-objcopy" \
    "$topdir/bin/llvm-strip" \
    "$topdir/lib/clang" \
    "$topdir/lib/*.so*" \
    "$topdir/lib/x86_64-unknown-linux-gnu" \
    "$topdir/include"

  [ -x "$tmp/install/bin/clang" ] || die "unpacked LLVM archive did not contain bin/clang"
  rm -rf "$dest"
  mv "$tmp/install" "$dest"
}

fetch_blood
fetch_clang

blood_bin="$toolchain_dir/blood-$BLOOD_VERSION/blood"
cc_bin=$(find_system_clang || echo "$toolchain_dir/llvm-$LLVM_VERSION/bin/clang")

if [ "${1:-}" = "--print-env" ]; then
  # Blood v0.0.30 refuses BLOOD_CACHE_DIR inside a git checkout, so caches go under
  # $DEV_SCRATCH (or $TMPDIR) while the compiler, Clang, home, and store stay in blood/.toolchain/.
  scratch_base="${DEV_SCRATCH:-${TMPDIR:-/tmp}}/plex-axi-blood-cache-$(id -u)"
  mkdir -p "$toolchain_dir/home" "$toolchain_dir/store" "$scratch_base/cache" "$scratch_base/pkgs"
  chmod 0700 "$toolchain_dir/home" "$toolchain_dir/store" "$scratch_base" "$scratch_base/cache" "$scratch_base/pkgs"
  printf 'BLOOD_BIN=%q\n' "$blood_bin"
  printf 'BLOOD_CC=%q\n' "$cc_bin"
  printf 'BLOOD_HOME=%q\n' "$toolchain_dir/home"
  printf 'BLOOD_DB=%q\n' "$toolchain_dir/store"
  printf 'BLOOD_CACHE_DIR=%q\n' "$scratch_base/cache"
  printf 'BLOOD_PKG_CACHE=%q\n' "$scratch_base/pkgs"
  printf 'BLOOD_JOBS=%q\n' "${BLOOD_JOBS:-8}"
fi
