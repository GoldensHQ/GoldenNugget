#!/usr/bin/env bash
# Build the simpleidevice native engine on Windows, inside an MSYS2 UCRT64
# shell (the official Windows build path for the libimobiledevice stack).
#
# Usage (from the repository root, in a UCRT64 shell):
#   tools/build_simpleidevice_msys2.sh
#
# CI installs the toolchain and the dependency packages first (all UCRT64):
#   mingw-w64-ucrt-x86_64-toolchain
#   mingw-w64-ucrt-x86_64-libplist
#   mingw-w64-ucrt-x86_64-libusbmuxd
#   mingw-w64-ucrt-x86_64-libimobiledevice-glue
#   mingw-w64-ucrt-x86_64-openssl
#   mingw-w64-ucrt-x86_64-curl
#   autoconf automake libtool make pkgconf tar bzip2
#
# Output: idevice/ with the fork's libimobiledevice DLL, the libplist DLL it
# shares with the Python layer, and every other UCRT64 runtime DLL it links, so
# the frozen app needs no system install (Apple Devices/iTunes still provides
# the usbmuxd service on localhost:27015).
#
# compile.py bundles the folder with --add-binary and src/__init__.py adds it to
# the process DLL search path before ctypes loads the engine.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$REPO_ROOT"
output="$REPO_ROOT/idevice"
# RUNNER_TEMP arrives as a Windows path (e.g. D:\a\_temp) inside the MSYS2
# shell, which libtool rejects ("argument to -rpath is not absolute") because
# the backslashes are consumed as escapes. Normalize it to a POSIX path.
if [ -n "${RUNNER_TEMP:-}" ] && command -v cygpath >/dev/null 2>&1; then
  _runner_temp="$(cygpath -u "$RUNNER_TEMP")"
else
  _runner_temp="${RUNNER_TEMP:-${TMPDIR:-/tmp}}"
fi
build_root="${_runner_temp}/goldennugget-simpleidevice-win"
prefix="$build_root/prefix"
sid_src="$REPO_ROOT/src/simpleidevice"

if compgen -G "$output/libimobiledevice-1.0*.dll" >/dev/null \
   && [ "${GOLDENNUGGET_FORCE_SIMPLEIDEVICE_BUILD:-0}" != "1" ]; then
  echo "[+] simpleidevice engine already built in $output"
  exit 0
fi

if [ ! -x "$sid_src/configure" ]; then
  echo "error: $sid_src/configure is missing; run submodule update --init" >&2
  exit 1
fi
for tool in gcc make pkg-config; do
  if ! command -v "$tool" >/dev/null 2>&1; then
    echo "error: '$tool' is required (run this inside the MSYS2 UCRT64 shell)." >&2
    exit 1
  fi
done
if ! pkg-config --exists 'libcurl >= 7.86'; then
  echo "error: libcurl >= 7.86 is required (install mingw-w64-ucrt-x86_64-curl)." >&2
  exit 1
fi

jobs="${GOLDENNUGGET_BUILD_JOBS:-$(nproc)}"
if ! [[ "$jobs" =~ ^[1-9][0-9]*$ ]]; then
  echo "::error::GOLDENNUGGET_BUILD_JOBS must be a positive integer" >&2
  exit 1
fi

mkdir -p "$build_root" "$prefix/lib/pkgconfig" "$output"

# libimobiledevice 1.4.0's configure hard-requires libtatsu even though the
# simpleidevice engine (src/) never links it. MSYS2 does not package libtatsu,
# and building it would pull in libcurl (and its DLL) for something no shipped
# object references, so satisfy the pkg-config probe with a stub `.pc`. If the
# engine ever starts linking tatsu, the link step fails here and this must be
# replaced with a real build.
cat > "$prefix/lib/pkgconfig/libtatsu-1.0.pc" <<'PC'
prefix=/nonexistent
exec_prefix=${prefix}
libdir=${exec_prefix}/lib
includedir=${prefix}/include

Name: libtatsu
Description: build-time-only stub (the simpleidevice engine does not link libtatsu)
Version: 1.0.5
Libs:
Cflags:
PC

export PKG_CONFIG_PATH="$prefix/lib/pkgconfig:/ucrt64/lib/pkgconfig:${PKG_CONFIG_PATH:-}"

# The shipped configure/aclocal.m4/Makefile.in were generated with a specific
# automake (aclocal-1.20). MSYS2 may ship a different version, and make would
# otherwise try to regenerate them and fail with "aclocal-1.20: not found".
# Touch the maintainer files so make never considers them out of date.
touch "$sid_src"/aclocal.m4 "$sid_src"/configure
find "$sid_src" -name 'Makefile.in' -exec touch {} +

# zsign is written for MSVC. Provide a MinGW-compatible common_win32.h and
# guard the MSVC-only constructs so it builds with the UCRT64 toolchain.
zsign_common="$sid_src/3rd_party/zsign/src/common"
cat > "$zsign_common/common_win32.h" <<'EOF'
#pragma once

#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <shlobj.h>
#include <shlwapi.h>
#include <shellapi.h>
#include <direct.h>
#include <getopt.h>

#ifndef PATH_MAX
#define PATH_MAX 4096
#endif

#define _fopen64(fp, path, mode) { fp = fopen(path, mode); }
#define _fseeki64 fseeko
#define _ftelli64 ftello
EOF
# bundle.cpp: fopen_s and the iconv codepage helpers are MSVC-only.
sed -i 's/#ifdef _WIN32/#ifdef _MSC_VER/g' "$sid_src/3rd_party/zsign/src/bundle.cpp"
# archive.cpp: localtime_s and the iconv codepage helpers are MSVC-only.
sed -i 's/#ifdef _WIN32/#ifdef _MSC_VER/g' "$sid_src/3rd_party/zsign/src/common/archive.cpp"
# archive.cpp: localtime_r is not available on MinGW; use standard localtime.
sed -i 's/localtime_r(&st\.st_mtime, \&tm)/{ struct tm *_lt = localtime(\&st.st_mtime); if (_lt) tm = *_lt; }/' "$sid_src/3rd_party/zsign/src/common/archive.cpp"
# json.cpp: the fopen_s block is MSVC-only; keep the rest of the _WIN32 blocks.
sed -i '0,/#ifdef _WIN32/s//#ifdef _MSC_VER/' "$sid_src/3rd_party/zsign/src/common/json.cpp"
# json.cpp: localtime_s is MSVC-only; use localtime_r on MinGW.
sed -i '1924s/.*/#ifdef _MSC_VER/' "$sid_src/3rd_party/zsign/src/common/json.cpp"
# json.cpp: localtime_r is not available on MinGW; use standard localtime.
sed -i 's/localtime_r(&t, \&ft)/{ struct tm *_lt = localtime(\&t); if (_lt) ft = *_lt; }/' "$sid_src/3rd_party/zsign/src/common/json.cpp"
# json.h: __int64 is MSVC-only; use standard headers on MinGW.
sed -i 's/#ifdef _WIN32/#ifdef _MSC_VER/' "$sid_src/3rd_party/zsign/src/common/json.h"
# certcheck.cpp: ssize_t is already provided by the MinGW headers.
sed -i 's/^typedef int ssize_t;.*/#ifndef __MINGW32__\ntypedef int ssize_t;\n#endif/' "$sid_src/3rd_party/zsign/src/certcheck.cpp"
# certcheck.cpp: pragma comment is MSVC-only.
sed -i '/#pragma comment(lib, "ws2_32.lib")/d' "$sid_src/3rd_party/zsign/src/certcheck.cpp"
# minizip: MinGW does not define the MSVC fopen64 helpers.
sed -i '/#if defined(USE_FILE32API)/i #ifdef __MINGW32__\n#define fopen64 fopen\n#define ftello64 ftello\n#define fseeko64 fseeko\n#endif' "$sid_src/3rd_party/zsign/src/third-party/minizip/ioapi.h"

echo "[+] building simpleidevice engine (Windows UCRT64)"
(
  export CFLAGS="-O2 -DDLL_EXPORT -DSIMPLEIDEVICE_BUILD"
  export CXXFLAGS="-O2 -DDLL_EXPORT -DSIMPLEIDEVICE_BUILD"
  export LDFLAGS=""
  export LIBS="-lws2_32 ${LIBS:-}"
  cd "$sid_src"
  if [ -f Makefile ] && [ -f config.status ]; then
    make distclean >/dev/null 2>&1 || true
  fi
  ./configure --prefix="$prefix" --enable-shared --disable-static \
    --disable-dependency-tracking --without-cython --without-readline
  # -fvisibility=hidden (added by configure's GLOBAL_CFLAGS) hides every symbol
  # that is not explicitly annotated, which on MinGW leaves the sid_* API
  # (and libimobiledevice's) unexported even though the headers annotate them
  # with __declspec(dllexport): the attribute does not reliably propagate to
  # the definition under MinGW. Drop the flag so the DLL exports its public API.
  _gcflags="-Wall -Wextra -Wmissing-declarations -Wredundant-decls -Wshadow -Wpointer-arith -Wwrite-strings -Wswitch-default -Wno-unused-parameter -fsigned-char"
  make -C 3rd_party -j "$jobs" GLOBAL_CFLAGS="$_gcflags"
  make -C common -j "$jobs" GLOBAL_CFLAGS="$_gcflags"
  make -C src -j "$jobs" GLOBAL_CFLAGS="$_gcflags"
)

main_lib="$(for f in "$sid_src"/src/.libs/libimobiledevice-1.0*.dll; do
  if [ -f "$f" ] && [ ! -L "$f" ]; then printf '%s\n' "$f"; break; fi
done)"
if [ -z "$main_lib" ]; then
  echo "error: the simpleidevice DLL was not produced" >&2
  exit 1
fi

rm -rf "$output"
mkdir -p "$output/licenses"
cp "$main_lib" "$output/"

# The frozen app runs outside MSYS2, so every UCRT64 DLL the engine links must
# travel with it. Restrict the ldd walk to /ucrt64: the Windows system DLLs
# (kernel32, ws2_32, ...) are always present and must NOT be copied. ``ldd``
# prints the full transitive closure, so the glue/usbmuxd/plist/ssl/crypto
# chain the engine imports comes along even though only the engine is scanned.
ldd "$main_lib" | awk '{ for (i = 1; i <= NF; i++) if (tolower($i) ~ /ucrt64.*\.dll$/) print $i }' \
  | sort -u | while read -r dll; do
    [ -n "$dll" ] && cp -f "$dll" "$output/"
  done

# The shared libplist is the one dependency the Python layer loads itself, so
# its exact bundled name matters (the loader gets it through an env var).
plist_dll="$(ls "$output"/libplist-*.dll 2>/dev/null | head -1)"
if [ -z "$plist_dll" ]; then
  echo "error: the shared libplist DLL was not copied into $output" >&2
  exit 1
fi

copy_license() { # source destination-name
  if [ -f "$1" ]; then cp "$1" "$output/licenses/$2"; fi
}
copy_license "$sid_src/COPYING" libimobiledevice-LGPL-2.1.txt
copy_license "/ucrt64/share/licenses/libplist/COPYING" libplist-LGPL-2.1.txt
copy_license "/ucrt64/share/licenses/libusbmuxd/COPYING" libusbmuxd-LGPL-2.1.txt
copy_license "/ucrt64/share/licenses/libimobiledevice-glue/COPYING" libimobiledevice-glue-LGPL-2.1.txt
copy_license "/ucrt64/share/licenses/openssl/LICENSE.txt" openssl-Apache-2.0.txt

# No unresolved imports: a missing UCRT64 DLL would only surface on a user's
# machine, where the frozen app fails at the first device scan.
if ldd "$output/$(basename "$main_lib")" | grep -qi 'not found'; then
  echo "error: the bundled engine has unresolved DLL imports:" >&2
  ldd "$output/$(basename "$main_lib")" >&2
  exit 1
fi

# Prove the freshly built engine loads and exposes the sid_* API (same gate as
# the app's `engine_status`). ``python`` is the build environment's interpreter.
py="${PYTHON:-python}"
# Resolve a relative interpreter path against the repo root before we cd into
# the build directory below.
if [[ "$py" != /* && "$py" != *:* && -x "$REPO_ROOT/$py" ]]; then
  py="$REPO_ROOT/$py"
fi
if command -v "$py" >/dev/null 2>&1; then
  echo "[+] verifying the engine loads"
  # Run the import check from a directory that does not contain a
  # ``simpleidevice`` package: the repository root carries a ``simpleidevice``
  # entry (a symlink on POSIX, and a real copy/junction on Windows) that
  # shadows the src/simpleidevice/python copy and makes Python see two module
  # objects for the same name, which is what produced the
  # "partially initialized module" circular import on Windows.  Only the src
  # tree (PYTHONPATH) must be on sys.path here.
  SIMPLEIDEVICE_LIBRARY="$output/$(basename "$main_lib")" \
  SIMPLEIDEVICE_PLIST_LIBRARY="$plist_dll" \
  PYTHONPATH="$sid_src/python" \
  bash -c 'cd "$1" && shift && exec "$@"' _ "$build_root" \
  "$py" - <<'PY'
import os
import sys
from pathlib import Path

# Drop the (possibly simpleidevice-shadowing) current working directory from
# sys.path so the engine is imported solely from src/simpleidevice/python.
sys.path = [p for p in sys.path if p not in ("", ".")]

# ctypes loads the engine by full path, but its own imports (libplist,
# libusbmuxd, ...) are looked up next; add the bundle to the DLL search path so
# the load check exercises exactly what the frozen app will do.
if hasattr(os, "add_dll_directory"):
    os.add_dll_directory(str(Path(os.environ["SIMPLEIDEVICE_LIBRARY"]).parent))

from simpleidevice._library import library, library_path

try:
    lib = library()
except Exception as exc:
    raise SystemExit(f"[!] could not load engine: {exc}")
lib.sid_backup2_run
lib.sid_keyring_available
path = Path(library_path())
print(f"[+] simpleidevice engine OK: {path} ({path.stat().st_size} bytes)")
PY
else
  echo "[!] no python interpreter for the load check (set PYTHON=...)"
fi

echo "[+] simpleidevice engine ready: $output"
ls -1 "$output"
