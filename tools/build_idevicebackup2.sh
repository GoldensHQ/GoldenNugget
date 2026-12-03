#!/usr/bin/env bash
# Build libimobiledevice's idevicebackup2 for the frozen app (Phase 3 backend).
#
# Usage: tools/build_idevicebackup2.sh [universal2 | native]
#
#   universal2 — macOS only: OpenSSL is built once per architecture and lipo
#     merged, the rest of the stack is compiled with fat -arch flags, so the
#     bundled tool runs on both halves of the Universal2 app.
#   native (default) — build for the running host (Linux x86_64/aarch64, macOS).
#
# The product is ONE self-contained executable, idevice/idevicebackup2: every
# library in the stack (OpenSSL, libplist, libimobiledevice-glue, libusbmuxd,
# libimobiledevice) is linked statically, so a user machine needs nothing
# installed for the backend to work. libimobiledevice and its siblings
# are LGPL-2.1 — their licence texts are written next to the binary in
# idevice/licenses/ and therefore ship inside the app.
#
# compile.py bundles the folder with --add-binary=idevice;idevice, which lands
# it in sys._MEIPASS/idevice/ — where
# src/restore/restore.py::_idevicebackup2_binary() looks for it. Do not switch
# that to --add-data: on macOS .app bundles PyInstaller puts data into
# Contents/Resources and binaries into Contents/Frameworks (= _MEIPASS), so an
# --add-data folder would be a tool the app can never find.
#
# Windows does not use this script: the build-windows job copies
# idevicebackup2.exe and its DLLs out of the MSYS2 package, which is the
# official Windows build path for libimobiledevice.
#
# Rebuilding is skipped when idevice/idevicebackup2 already exists (CI caches
# the folder); GOLDENNUGGET_FORCE_IDEVICE_BUILD=1 rebuilds anyway.
set -euo pipefail

mode="${1:-native}"
case "$mode" in
  universal2|native) ;;
  *) echo "usage: $0 [universal2 | native]" >&2; exit 2 ;;
esac

REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$REPO_ROOT"
output="$REPO_ROOT/idevice"
binary="$output/idevicebackup2"
build_root="${RUNNER_TEMP:-${TMPDIR:-/tmp}}/goldennugget-idevice"
prefix="$build_root/prefix"
openssl_prefix="$build_root/openssl"

mkdir -p "$build_root" "$prefix" "$output"

if [ -x "$binary" ] && [ "${GOLDENNUGGET_FORCE_IDEVICE_BUILD:-0}" != "1" ]; then
  echo "[+] idevicebackup2 already built: $("$binary" --version 2>/dev/null | head -1)"
  echo "    (GOLDENNUGGET_FORCE_IDEVICE_BUILD=1 rebuilds it)"
  exit 0
fi

case "$(uname -s)" in
  Darwin) host=darwin ;;
  Linux) host=linux ;;
  *)
    echo "error: this script builds libimobiledevice on macOS and Linux only;" >&2
    echo "       Windows bundles the MSYS2 package in the build workflow." >&2
    exit 1
    ;;
esac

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

# OpenSSL's Configure opens with `use FindBin` and `use lib`. RPM distros split
# the core modules out of the perl interpreter, so AlmaLinux (the manylinux
# build image) has a perl that dies with "Can't locate FindBin.pm in @INC"
# unless the perl-core metapackage is installed — OpenSSL's own build notes ask
# RPM users for perl-core rather than perl.
if ! perl -MFindBin -Mlib -e1 >/dev/null 2>&1; then
  echo "error: perl is missing core modules (FindBin/lib) that OpenSSL's" >&2
  echo "       Configure needs; install the full core perl:" >&2
  echo "       AlmaLinux/manylinux: yum install perl-core;" >&2
  echo "       Debian/Ubuntu: apt-get install perl." >&2
  exit 1
fi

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
  cflags="-O2"
  ldflags=""
fi

export PKG_CONFIG_PATH="$prefix/lib/pkgconfig:$openssl_prefix/lib/pkgconfig"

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
    ./configure --prefix="$prefix" --enable-static --disable-shared \
      --disable-dependency-tracking "$@"
    make -j "$jobs"
    make install
  )
}

# ------------------------------------------------------------------ OpenSSL
# libimobiledevice 1.4.0 refuses to configure without a TLS backend. Static
# OpenSSL keeps the bundled tool free of any runtime library on the user's
# machine (a Homebrew/MacPorts dylib would make it unportable).
openssl_version=3.5.9
openssl_sha=603f5602e2eef00d77fbd429d34dcd5822bb301757a1bc9cdb24c670f1eb859a
openssl_src="$build_root/openssl-$openssl_version"
# fetch() handles the .tar.bz2 project tarballs; OpenSSL ships a .tar.gz.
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
    sed_inplace "s|$build_root/openssl-arm64|$openssl_prefix|g" "$pc"
    sed_inplace "s|$build_root/openssl-x86_64|$openssl_prefix|g" "$pc"
  done
else
  build_openssl_slice "$(uname -m)"
  cp -R "$build_root/openssl-$(uname -m)/." "$openssl_prefix/"
fi

# ------------------------------------------------- the libimobiledevice stack
# Order matters: libusbmuxd needs libimobiledevice-glue, and libimobiledevice
# needs everything. Versions are the ones libimobiledevice 1.4.0 was released
# against.
build_component libplist 2.7.0 \
  "https://github.com/libimobiledevice/libplist/releases/download/2.7.0/libplist-2.7.0.tar.bz2" \
  "7ac42301e896b1ebe3c654634780c82baa7cb70df8554e683ff89f7c2643eb8b" \
  --without-cython

build_component libimobiledevice-glue 1.3.2 \
  "https://github.com/libimobiledevice/libimobiledevice-glue/releases/download/1.3.2/libimobiledevice-glue-1.3.2.tar.bz2" \
  "6489a3411b874ecd81c87815d863603f518b264a976319725e0ed59935546774"

build_component libusbmuxd 2.1.1 \
  "https://github.com/libimobiledevice/libusbmuxd/releases/download/2.1.1/libusbmuxd-2.1.1.tar.bz2" \
  "5546f1aba1c3d1812c2b47d976312d00547d1044b84b6a461323c621f396efce"

# libtatsu is NOT built. libimobiledevice 1.4.0's configure hard-requires it,
# but the only thing that uses it is the ideviceimagemounter tool; the library
# (and idevicebackup2) never calls into it, and building it would drag libcurl
# — which libtatsu requires and manylinux does not ship — into the toolchain
# only to leave it out of the final link anyway. A pkg-config stub satisfies
# the configure check, and the shipped binary is the same as a real libtatsu
# build: no libcurl reference at all.
mkdir -p "$prefix/lib/pkgconfig"
cat > "$prefix/lib/pkgconfig/libtatsu-1.0.pc" <<'EOF'
Name: libtatsu
Description: not built - configure-time placeholder, nothing in this build links it
Version: 1.0.5
Libs:
Cflags:
EOF

# libimobiledevice is built TARGETED, not with plain `make`: the other tools/
# targets (ideviceimagemounter and friends) are not part of the backend and are
# never built, so idevicebackup2 stops at the libraries it actually needs.
libimobiledevice_src="$(fetch libimobiledevice 1.4.0 \
  "https://github.com/libimobiledevice/libimobiledevice/releases/download/1.4.0/libimobiledevice-1.4.0.tar.bz2" \
  "23cc0077e221c7d991bd0eb02150a0d49199bcca1ddf059edccee9ffd914939d")"
if [ ! -d "$libimobiledevice_src" ]; then
  echo "error: could not unpack libimobiledevice 1.4.0" >&2
  exit 1
fi
echo "[+] building libimobiledevice 1.4.0 (${arch_flags:-native}), tool target only"
(
  export CFLAGS="$cflags"
  export CXXFLAGS="$cflags"
  export LDFLAGS="$ldflags"
  cd "$libimobiledevice_src"
  if [ -f Makefile ] && [ -f config.status ]; then
    make distclean >/dev/null 2>&1 || true
  fi
  ./configure --prefix="$prefix" --enable-static --disable-shared \
    --disable-dependency-tracking --without-cython --without-readline
  make -C 3rd_party -j "$jobs"
  make -C common -j "$jobs"
  make -C src -j "$jobs"
  make -C tools -j "$jobs" idevicebackup2
)

# ------------------------------------------------------------------ package
built="$libimobiledevice_src/tools/idevicebackup2"
if [ ! -x "$built" ]; then
  echo "error: $built was not produced" >&2
  exit 1
fi

rm -rf "$output"
mkdir -p "$output/licenses"
cp "$built" "$binary"
chmod +x "$binary"
strip "$binary" 2>/dev/null || true

copy_license() { # source destination-name
  if [ -f "$1" ]; then
    cp "$1" "$output/licenses/$2"
  fi
}
copy_license "$build_root/libimobiledevice-1.4.0/COPYING" libimobiledevice-LGPL-2.1.txt
copy_license "$build_root/libplist-2.7.0/COPYING" libplist-LGPL-2.1.txt
copy_license "$build_root/libusbmuxd-2.1.1/COPYING" libusbmuxd-LGPL-2.1.txt
copy_license "$build_root/libimobiledevice-glue-1.3.2/COPYING" libimobiledevice-glue-LGPL-2.1.txt
copy_license "$build_root/openssl-$openssl_version/LICENSE.txt" openssl-Apache-2.0.txt

# --------------------------------------------------------------- validation
# A statically linked tool must not drag in a dylib from the build host: the
# frozen app would die on a user machine without that exact path.
if [ "$host" = darwin ]; then
  refs="$(otool -L "$binary")"
  found_arches="$(lipo -archs "$binary")"
  if [ "$mode" = universal2 ]; then
    for arch in arm64 x86_64; do
      case " $found_arches " in
        *" $arch "*) ;;
        *) echo "error: $binary has no $arch slice ($found_arches)" >&2; exit 1 ;;
      esac
    done
  fi
else
  refs="$(ldd "$binary" 2>&1 || true)"
fi
case "$refs" in
  *"$build_root"*|*"/opt/homebrew/"*|*"/usr/local/"*|*"libssl."*|*"libcrypto."*|*"not found"*)
    echo "error: $binary depends on build-host libraries:" >&2
    echo "$refs" >&2
    exit 1
    ;;
esac

version_line="$("$binary" --version 2>&1 | head -1)"
case "$version_line" in
  *idevicebackup2*) ;;
  *) echo "error: 'idevicebackup2 --version' printed: $version_line" >&2; exit 1 ;;
esac

echo "[+] idevicebackup2 ready: $binary"
echo "    $version_line"
echo "    size: $(wc -c < "$binary") bytes, arch: ${found_arches:-$(uname -m)}"
