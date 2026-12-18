#!/usr/bin/env bash
# Build the simpleidevice native engine for the frozen app.
#
# Usage: tools/build_simpleidevice.sh [universal2 | native]
#
#   universal2 — macOS only: OpenSSL is built once per architecture and lipo
#     merged, the rest of the stack is compiled with fat -arch flags, so the
#     bundled library runs on both halves of the Universal2 app.
#   native (default) — build for the running host (Linux x86_64/aarch64, macOS).
#
# Output: idevice/ containing
#   libimobiledevice-1.0.{dylib,so,dll}  the simpleidevice fork (sid_* API)
#   libplist-2.0.{dylib,so*,dll}         SHARED on purpose: simpleidevice's
#                                        Python layer loads libplist itself for
#                                        plist conversion, so libimobiledevice
#                                        must use the very same copy (two static
#                                        copies would hand plist handles across
#                                        two builds of the same ABI).
#   licenses/
#
# Everything else — OpenSSL, curl, libusbmuxd, libimobiledevice-glue, libtatsu —
# is linked statically, so a user machine needs nothing installed. System libzip
# is not used at all: the engine reads IPA archives with the minizip copy in
# 3rd_party/zsign (only the ideviceinstaller tool needs libzip, and that is
# optional).
#
# compile.py bundles the folder with --add-binary=idevice;idevice, which lands
# it in sys._MEIPASS/idevice. simpleidevice/_library.py and src/__init__.py look
# there (the latter also points idevice_bindings at the same files). Windows
# builds with tools/build_simpleidevice_msys2.sh from the UCRT64 shell.
#
# Rebuilding is skipped when idevice/ already holds the engine (CI caches the
# folder); GOLDENNUGGET_FORCE_SIMPLEIDEVICE_BUILD=1 rebuilds anyway.
set -euo pipefail

mode="${1:-native}"
case "$mode" in
  universal2|native) ;;
  *) echo "usage: $0 [universal2 | native]" >&2; exit 2 ;;
esac

REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$REPO_ROOT"
output="$REPO_ROOT/idevice"
build_root="${RUNNER_TEMP:-${TMPDIR:-/tmp}}"
build_root="${build_root%/}/goldennugget-simpleidevice"
prefix="$build_root/prefix"
openssl_prefix="$build_root/openssl"
sid_src="$REPO_ROOT/src/simpleidevice"

case "$(uname -s)" in
  Darwin) host=darwin ;;
  Linux) host=linux ;;
  *)
    echo "error: this script builds simpleidevice on macOS and Linux only;" >&2
    echo "       Windows runs tools/build_simpleidevice_msys2.sh." >&2
    exit 1
    ;;
esac

if [ -e "$output/libimobiledevice-1.0.dylib" ] \
   || [ -e "$output/libimobiledevice-1.0.so" ] \
   || compgen -G "$output/libimobiledevice-1.0*.so" >/dev/null \
   || [ -e "$output/libimobiledevice-1.0.dll" ]; then
  if [ "${GOLDENNUGGET_FORCE_SIMPLEIDEVICE_BUILD:-0}" != "1" ]; then
    echo "[+] simpleidevice engine already built in $output"
    echo "    (GOLDENNUGGET_FORCE_SIMPLEIDEVICE_BUILD=1 rebuilds it)"
    exit 0
  fi
fi

if [ ! -x "$sid_src/configure" ]; then
  echo "error: $sid_src/configure is missing; run submodule update --init" >&2
  exit 1
fi

if [ -n "${GOLDENNUGGET_BUILD_JOBS:-}" ]; then
  jobs="$GOLDENNUGGET_BUILD_JOBS"
elif [ "$host" = darwin ]; then
  jobs="$(sysctl -n hw.ncpu)"
else
  jobs="$(getconf _NPROCESSORS_ONLN 2>/dev/null || nproc)"
fi
if ! [[ "$jobs" =~ ^[1-9][0-9]*$ ]]; then
  echo "::error::GOLDENNUGGET_BUILD_JOBS must be a positive integer" >&2
  exit 1
fi

for tool in make perl pkg-config curl tar bzip2; do
  if ! command -v "$tool" >/dev/null 2>&1; then
    echo "error: '$tool' is required (Linux: pkgconf-pkg-config + bzip2;" >&2
    echo "       macOS: brew install pkg-config)." >&2
    exit 1
  fi
done

# ---------------------------------------------------------------- toolchain
if [ "$host" = darwin ]; then
  export MACOSX_DEPLOYMENT_TARGET="${MACOSX_DEPLOYMENT_TARGET:-14.4}"
  export SDKROOT="${SDKROOT:-$(xcrun --sdk macosx --show-sdk-path)}"
  if [ "$mode" = universal2 ]; then
    arch_flags="-arch arm64 -arch x86_64"
    arches="arm64 x86_64"
  else
    arch_flags="-arch $(uname -m)"
    arches="$(uname -m)"
  fi
  # NOT exported: OpenSSL's Configure would mix the fat arch flags into each
  # per-architecture slice and its arm_arch.h probe fails with "unsupported
  # ARM architecture". Only the libimobiledevice stack gets these flags.
  cflags="$arch_flags -mmacosx-version-min=$MACOSX_DEPLOYMENT_TARGET -isysroot $SDKROOT -O2"
  ldflags="$cflags"
else
  if [ "$mode" = universal2 ]; then
    echo "error: universal2 is a macOS-only mode" >&2
    exit 1
  fi
  # -fPIC is mandatory: the stack is compiled to static archives and then
  # linked into a SHARED library; non-PIC objects fail with
  # "relocation R_X86_64_32S ... can not be used when making a shared object".
  cflags="-O2 -fPIC"
  ldflags="-fPIC"
  arches="$(uname -m)"
fi

mkdir -p "$build_root" "$prefix" "$output"
export PKG_CONFIG_PATH="$prefix/lib/pkgconfig:$openssl_prefix/lib/pkgconfig:/opt/local/lib/pkgconfig"

check_sha() { # file sha256
  if command -v sha256sum >/dev/null 2>&1; then
    echo "$2  $1" | sha256sum -c -
  else
    echo "$2  $1" | shasum -a 256 -c -
  fi
}

sed_inplace() { # expression file
  if [ "$host" = darwin ]; then
    sed -i '' -e "$1" "$2"
  else
    sed -i -e "$1" "$2"
  fi
}

fetch() { # name version url sha256 -> prints the extracted source dir
  # Every progress line goes to stderr: stdout is captured by the caller.
  local name="$1" version="$2" url="$3" sha="$4"
  local archive="$build_root/$name-$version.tar.bz2"
  local src="$build_root/$name-$version"
  if [ ! -d "$src" ]; then
    if [ ! -f "$archive" ]; then
      echo "[+] downloading $name $version" >&2
      curl --fail --location --retry 3 --output "$archive" "$url" >&2
    fi
    check_sha "$archive" "$sha" >&2
    tar -xjf "$archive" -C "$build_root" >&2
  fi
  echo "$src"
}

build_component() { # name version url sha256 [configure args...]
  local name="$1" version="$2" url="$3" sha="$4"
  shift 4
  local src
  src="$(fetch "$name" "$version" "$url" "$sha")"
  if [ ! -d "$src" ]; then
    echo "error: could not unpack $name $version ($src)" >&2
    exit 1
  fi
  echo "[+] building $name $version (${arch_flags:-native})"
  (
    # Fat flags must reach C++ too: libplist builds its C++ bindings and a
    # C++ test binary, and a CXXFLAGS-less libtool linked x86_64 objects into
    # an arm64 slice ("found architecture 'x86_64', required 'arm64'").
    export CFLAGS="$cflags"
    export CXXFLAGS="$cflags"
    export LDFLAGS="$ldflags"
    cd "$src"
    # A previous run with other flags leaves objects make considers current.
    if [ -f Makefile ] && [ -f config.status ]; then
      make distclean >/dev/null 2>&1 || true
    fi
    # Release tarballs ship a pre-generated configure; autotools are not needed.
    ./configure --prefix="$prefix" --disable-dependency-tracking "$@"
    make -j "$jobs"
    make install
  )
}

# ------------------------------------------------------------------ OpenSSL
# libimobiledevice 1.4.0 refuses to configure without a TLS backend. Static
# OpenSSL keeps the bundled engine free of any runtime library on the user's
# machine (a Homebrew/MacPorts dylib would make it unportable).
openssl_version=3.5.9
openssl_sha=603f5602e2eef00d77fbd429d34dcd5822bb301757a1bc9cdb24c670f1eb859a
openssl_src="$build_root/openssl-$openssl_version"
if [ ! -d "$openssl_src" ]; then
  archive="$build_root/openssl-$openssl_version.tar.gz"
  if [ ! -f "$archive" ]; then
    echo "[+] downloading OpenSSL $openssl_version"
    curl --fail --location --retry 3 --output "$archive" \
      "https://github.com/openssl/openssl/releases/download/openssl-$openssl_version/openssl-$openssl_version.tar.gz"
  fi
  check_sha "$archive" "$openssl_sha"
  tar -xzf "$archive" -C "$build_root"
fi

build_openssl_slice() { # arch -> installs into $build_root/openssl-<arch>
  local arch="$1" target
  if [ "$host" = darwin ]; then
    target="darwin64-$arch-cc"
  elif [ "$arch" = aarch64 ]; then
    target="linux-aarch64"
  else
    target="linux-x86_64"
  fi
  echo "[+] building OpenSSL $openssl_version ($target)"
  mkdir -p "$build_root/openssl-build-$arch"
  # Linux images have no /usr/bin/clang; there the system cc is the compiler.
  local cc="${CC:-}"
  if [ -z "$cc" ]; then
    if [ "$host" = darwin ]; then cc=/usr/bin/clang; else cc=cc; fi
  fi
  (
    unset CFLAGS CXXFLAGS LDFLAGS
    cd "$build_root/openssl-build-$arch"
    CC="$cc" perl "$openssl_src/Configure" "$target" \
      no-shared no-tests no-module --libdir=lib \
      --prefix="$build_root/openssl-$arch"
    make -j "$jobs" build_libs
    make install_dev
  )
}

if [ "$host" = darwin ] && [ "$mode" = universal2 ]; then
  for arch in arm64 x86_64; do
    build_openssl_slice "$arch"
  done
  echo "[+] merging universal2 OpenSSL into $openssl_prefix"
  mkdir -p "$openssl_prefix/lib/pkgconfig"
  cp -R "$build_root/openssl-arm64/include" "$openssl_prefix/"
  for lib in libcrypto.a libssl.a; do
    lipo -create \
      "$build_root/openssl-arm64/lib/$lib" \
      "$build_root/openssl-x86_64/lib/$lib" \
      -output "$openssl_prefix/lib/$lib"
  done
  cp "$build_root/openssl-arm64/lib/pkgconfig/"*.pc "$openssl_prefix/lib/pkgconfig/"
  for pc in "$openssl_prefix/lib/pkgconfig/"*.pc; do
    sed_inplace "s|/openssl-arm64|/openssl|g" "$pc"
    sed_inplace "s|/openssl-x86_64|/openssl|g" "$pc"
  done
else
  build_openssl_slice "$(uname -m)"
  cp -R "$build_root/openssl-$(uname -m)/." "$openssl_prefix/"
fi

# --------------------------------------------------------------------- curl
# Apple ID / anisette HTTP and the anisette V3 WebSocket ride libcurl. A system
# copy would drag the host's curl, its TLS backend and every library curl links
# into the bundle, so curl is built here static against the OpenSSL above, with
# only HTTP/HTTPS and WebSockets enabled and every optional dependency off.
build_component curl 8.14.1 \
  "https://curl.se/download/curl-8.14.1.tar.bz2" \
  "5760ed3c1a6aac68793fc502114f35c3e088e8cd5c084c2d044abdf646ee48fb" \
  --disable-shared --enable-static \
  --with-openssl="$openssl_prefix" \
  --enable-websockets --disable-manual \
  --without-libpsl --without-zlib --without-brotli --without-zstd \
  --without-nghttp2 --without-ngtcp2 --without-libidn2 --without-libssh2 \
  --disable-ldap --disable-ldaps --disable-rtsp --disable-dict \
  --disable-telnet --disable-tftp --disable-pop3 --disable-imap \
  --disable-smtp --disable-gopher --disable-mqtt --disable-smb

# ------------------------------------------------- the libimobiledevice stack
# Order matters: libusbmuxd needs libimobiledevice-glue, and libimobiledevice
# needs everything. Versions are the ones libimobiledevice 1.4.0 was released
# against.
#
# libplist is the ONE shared dependency (see the header): both the engine and
# the Python layer dlopen it, so a handle allocated by one is never freed or
# walked by a second copy of the library.
build_component libplist 2.7.0 \
  "https://github.com/libimobiledevice/libplist/releases/download/2.7.0/libplist-2.7.0.tar.bz2" \
  "7ac42301e896b1ebe3c654634780c82baa7cb70df8554e683ff89f7c2643eb8b" \
  --enable-shared --disable-static --without-cython

# Make libplist record a relocatable install name so anything linking against
# the build-tree copy (the engine) records @loader_path/libplist-2.0.dylib
# instead of a build-host path. This keeps the bundle portable even if the
# install_name_tool rewrite below misses a slice.
for plist_dylib in "$prefix"/lib/libplist-2*.dylib; do
  [ -f "$plist_dylib" ] || continue
  [ -L "$plist_dylib" ] && continue
  install_name_tool -id "@loader_path/libplist-2.0.dylib" "$plist_dylib" 2>/dev/null || true
done

build_component libimobiledevice-glue 1.3.2 \
  "https://github.com/libimobiledevice/libimobiledevice-glue/releases/download/1.3.2/libimobiledevice-glue-1.3.2.tar.bz2" \
  "6489a3411b874ecd81c87815d863603f518b264a976319725e0ed59935546774" \
  --enable-static --disable-shared

build_component libusbmuxd 2.1.1 \
  "https://github.com/libimobiledevice/libusbmuxd/releases/download/2.1.1/libusbmuxd-2.1.1.tar.bz2" \
  "5546f1aba1c3d1812c2b47d976312d00547d1044b84b6a461323c621f396efce" \
  --enable-static --disable-shared

# libimobiledevice 1.4.0's configure requires libtatsu even though the engine
# (src/) never links it. Build a stub .pc (as the Windows path does) instead of
# the real library, which would pull in libcurl and a runtime dependency on it.
mkdir -p "$prefix/lib/pkgconfig"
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

# ------------------------------------------------------- simpleidevice engine
# The fork adds the sid_* in-process API on top of libimobiledevice. Only its
# shared library is built (--disable-static); the static dependency archives
# installed above are linked into it.
# Prevent autotools from regenerating maintainer files with a version that may
# not be installed on the build host.
touch "$sid_src"/aclocal.m4 "$sid_src"/configure
find "$sid_src" -name 'Makefile.in' -exec touch {} +
echo "[+] building simpleidevice engine (${arch_flags:-native})"
(
  export CFLAGS="$cflags"
  export CXXFLAGS="$cflags"
  # $ORIGIN (Linux) makes the engine find the sibling libplist without any
  # environment set. Escaped so the shell never expands it.
  if [ "$host" = linux ]; then
    # The quotes and doubled dollar reach make: it turns $$ into $ and the
    # shell keeps $ORIGIN literal for the linker (without the quotes the shell
    # expands it to nothing, and make would turn $ORIGIN into RIGIN).
    export LDFLAGS="$ldflags -Wl,-rpath,'\$\$ORIGIN'"
  else
    export LDFLAGS="$ldflags"
  fi
  cd "$sid_src"
  if [ -f Makefile ] && [ -f config.status ]; then
    make distclean >/dev/null 2>&1 || true
  fi
  ./configure --prefix="$prefix" --enable-shared --disable-static \
    --disable-dependency-tracking --without-cython --without-readline
  make -C 3rd_party -j "$jobs"
  make -C common -j "$jobs"
  make -C src -j "$jobs"
)

# ------------------------------------------------------------------ package
# Pick the real file, never a libtool symlink.
pick_real() { # glob...
  local candidate
  for candidate in "$@"; do
    if [ -f "$candidate" ] && [ ! -L "$candidate" ]; then
      printf '%s\n' "$candidate"
      return 0
    fi
  done
  return 1
}

rm -rf "$output"
mkdir -p "$output/licenses"

main_lib="$(pick_real "$sid_src"/src/.libs/libimobiledevice-1.0*.dylib \
                     "$sid_src"/src/.libs/libimobiledevice-1.0*.so* \
                     "$sid_src"/src/.libs/libimobiledevice-1.0*.dll 2>/dev/null \
          || true)"
plist_lib="$(pick_real "$prefix"/lib/libplist-2.0*.dylib \
                      "$prefix"/lib/libplist-2.0*.so* 2>/dev/null \
           || true)"
if [ -z "$main_lib" ]; then
  echo "error: the simpleidevice shared library was not produced" >&2
  exit 1
fi
if [ -z "$plist_lib" ]; then
  echo "error: the shared libplist was not produced" >&2
  exit 1
fi

if [ "$host" = darwin ]; then
  main_name=libimobiledevice-1.0.dylib
  plist_name=libplist-2.0.dylib
  cp "$main_lib" "$output/$main_name"
  cp "$plist_lib" "$output/$plist_name"

  # Every bundled dylib resolves its siblings relative to itself, so the
  # bundle works from any install location and never reaches into the build
  # machine (the very failure mode that made the old release unportable).
  install_name_tool -id "@loader_path/$plist_name" "$output/$plist_name"
  install_name_tool -id "@loader_path/$main_name" "$output/$main_name"
  # The engine may reference libplist by its build-tree install name (a full
  # path into $prefix/lib). Rewrite every such reference (universal binaries
  # print one per architecture) so the bundle resolves its sibling copy.
  while IFS= read -r old_plist; do
    [ -z "$old_plist" ] && continue
    install_name_tool -change "$old_plist" "@loader_path/$plist_name" "$output/$main_name"
  done < <(otool -L "$output/$main_name" | grep -oE '[^[:space:]]*libplist[^[:space:]]*\.dylib' | sort -u)
  # Ad-hoc signing is required for dyld to load rewritten libraries on Apple
  # silicon (an invalid page hash aborts the process).
  for lib in "$output"/*.dylib; do
    codesign --force --sign - "$lib" >/dev/null 2>&1 || true
  done

  refs="$(otool -L "$output/$main_name")"
  if [ "$mode" = universal2 ]; then
    found_arches="$(lipo -archs "$output/$main_name")"
    for arch in arm64 x86_64; do
      case " $found_arches " in
        *" $arch "*) ;;
        *) echo "error: $main_name has no $arch slice ($found_arches)" >&2; exit 1 ;;
      esac
    done
  fi
else
  main_name=libimobiledevice-1.0.so
  # libplist must carry the SONAME the engine's DT_NEEDED names.
  plist_soname="$(readelf -d "$plist_lib" | sed -n 's/.*SONAME.*\[\(.*\)\].*/\1/p' | head -1)"
  : "${plist_soname:=libplist-2.0.so.3}"
  cp "$main_lib" "$output/$main_name"
  cp "$plist_lib" "$output/$plist_soname"
  # Discovery also tries the unversioned name; a filesystem copy (not a
  # symlink) survives PyInstaller.
  cp "$plist_lib" "$output/libplist-2.0.so"
  if command -v patchelf >/dev/null 2>&1; then
    patchelf --set-rpath '$ORIGIN' "$output/$main_name"
  else
    # patchelf is not always installed; rewrite the RUNPATH in place so the
    # build-prefix directory never leaks into the shipped binary.
    python3 - "$output/$main_name" <<'PY'
import sys
path = sys.argv[1]
data = bytearray(open(path, 'rb').read())
needle = b'/tmp/goldennugget-simpleidevice/prefix/lib:$ORIGIN'
i = data.find(needle)
if i >= 0:
    data[i:i+8] = b'$ORIGIN\x00'
    open(path, 'wb').write(data)
PY
  fi
  refs="$(ldd "$output/$main_name" 2>&1 || true)"
  if printf '%s\n' "$refs" | grep -q 'not found'; then
    echo "error: $main_name has unresolved libraries:" >&2
    echo "$refs" >&2
    exit 1
  fi
fi


copy_license() { # source destination-name
  if [ -f "$1" ]; then
    cp "$1" "$output/licenses/$2"
  fi
}
copy_license "$sid_src/COPYING" libimobiledevice-LGPL-2.1.txt
copy_license "$build_root/libplist-2.7.0/COPYING" libplist-LGPL-2.1.txt
copy_license "$build_root/libusbmuxd-2.1.1/COPYING" libusbmuxd-LGPL-2.1.txt
copy_license "$build_root/libimobiledevice-glue-1.3.2/COPYING" libimobiledevice-glue-LGPL-2.1.txt
copy_license "$build_root/curl-8.14.1/COPYING" curl-MIT.txt
copy_license "$build_root/libtatsu-1.0.5/COPYING" libtatsu-LGPL-2.1.txt
copy_license "$build_root/openssl-$openssl_version/LICENSE.txt" openssl-Apache-2.0.txt

# Prove the freshly built engine actually loads and exposes the sid_* API.
# ``engine_status`` is the exact gate the app and the CI smoke test use.
echo "[+] verifying the engine loads"
py="${PYTHON:-python}"
# Resolve a relative interpreter path against the repo root BEFORE we cd into
# the build directory below; otherwise the verify step looks for the venv under
# the build tree and fails with "No such file or directory".
if [[ "$py" != /* && "$py" != *:* && -x "$REPO_ROOT/$py" ]]; then
  py="$REPO_ROOT/$py"
fi
if ! command -v "$py" >/dev/null 2>&1; then
  echo "error: no python interpreter found (set PYTHON=/path/to/python)" >&2
  exit 1
fi
SIMPLEIDEVICE_LIBRARY="$output/$main_name" \
SIMPLEIDEVICE_PLIST_LIBRARY="$output/$( [ "$host" = darwin ] && echo "$plist_name" || echo "$plist_soname" )" \
PYTHONPATH="$sid_src/python" \
bash -c 'cd "$1" && shift && exec "$@"' _ "${TMPDIR:-/tmp}" \
"$py" - <<'PY'
import sys
from pathlib import Path

# Keep the engine importable solely from src/simpleidevice/python: the repo root
# carries a ``simpleidevice`` entry that shadows that copy and can make Python
# see two module objects for the same name.
sys.path = [p for p in sys.path if p not in ("", ".")]

from simpleidevice._api import lib
from simpleidevice._library import library_path

# Binding sid_backup2_run (and the keyring entry point) is what proves this
# is the fork and not a stock libimobiledevice; a missing symbol raises here.
lib().sid_backup2_run
lib().sid_keyring_available
path = Path(library_path())
print(f"[+] simpleidevice engine OK: {path} ({path.stat().st_size} bytes)")
PY

echo "[+] simpleidevice engine ready: $output"
echo "    main:  $main_name"
echo "    plist: $( [ "$host" = darwin ] && echo "$plist_name" || echo "$plist_soname" )"
echo "    arch:  ${found_arches:-$arches}"
