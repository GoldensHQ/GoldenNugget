"""Finalize the Universal2 app, verify compatibility and create ZIP and DMG."""
import hashlib
import json
import plistlib
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PyInstaller.utils.osx import set_dylib_dependency_paths, sign_binary
from macholib.mach_o import LC_BUILD_VERSION, LC_VERSION_MIN_MACOSX
from macholib.MachO import MachO

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / 'dist'
APP = DIST / 'GoldenNugget.app'
ICON_CATALOG = ROOT / 'src/qt/AppIcon.xcassets'
ICON_SOURCE = ICON_CATALOG / 'AppIcon.icon'
ICON_NAME = 'AppIcon'


def run(*args):
    subprocess.run([str(a) for a in args], check=True)


MACOS_FLOOR = '14.4'
MACOS_FLOOR_ENCODED = 14 << 16 | 4 << 8
MACH_O_MAGICS = {b'\xfe\xed\xfa\xce', b'\xce\xfa\xed\xfe', b'\xfe\xed\xfa\xcf',
                 b'\xcf\xfa\xed\xfe', b'\xca\xfe\xba\xbe', b'\xbe\xba\xfe\xca',
                 b'\xca\xfe\xba\xbf', b'\xbf\xba\xfe\xca'}


def _exceeds_floor(path):
    for header in MachO(str(path)).headers:
        for cmd, obj, _data in header.commands:
            version = (obj.minos if cmd.cmd == LC_BUILD_VERSION
                       else obj.version if cmd.cmd == LC_VERSION_MIN_MACOSX else 0)
            if version > MACOS_FLOOR_ENCODED:
                return True
    return False


def _slice_sdk(path):
    header = MachO(str(path)).headers[0]
    for cmd, obj, _data in header.commands:
        if cmd.cmd == LC_BUILD_VERSION:
            value = obj.sdk
            return f'{value >> 16}.{value >> 8 & 255}.{value & 255}'
    return MACOS_FLOOR


def enforce_macos_floor():
    """Keep bundled binaries loadable on the 14.4 floor.

    PyInstaller rewrites collected binaries with Xcode's install_name_tool.
    On the macOS 26 runner that tool stamps 26.0 as the minimum OS on the
    binaries it rewrites (the PySide6 binding modules), even though the shared
    Qt wheels were built for 14.4. Reset each slice's minimum back to the floor
    with vtool, keeping its SDK version, and re-sign it ad-hoc.
    """
    repaired = []
    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory)
        for path in sorted(APP.rglob('*')):
            if path.is_symlink() or not path.is_file():
                continue
            with path.open('rb') as stream:
                if stream.read(4) not in MACH_O_MAGICS:
                    continue
            if not _exceeds_floor(path):
                continue
            archs = subprocess.check_output(['lipo', '-archs', str(path)],
                                            text=True).split()
            slices = []
            for index, arch in enumerate(archs):
                thin = work / f'{len(repaired)}-{index}-{arch}'
                run('lipo', path, '-thin', arch, '-output', thin)
                if _exceeds_floor(thin):
                    fixed = work / f'{len(repaired)}-{index}-{arch}-fixed'
                    run('xcrun', 'vtool', '-set-build-version', 'macos',
                        MACOS_FLOOR, _slice_sdk(thin), '-replace',
                        '-output', fixed, thin)
                    thin = fixed
                slices.append(thin)
            merged = work / f'{len(repaired)}-merged'
            run('lipo', '-create', *slices, '-output', merged)
            shutil.copymode(path, merged)
            shutil.copy2(merged, path)
            sign_binary(str(path), None, None)
            repaired.append(str(path.relative_to(APP)))
            print(f'  repaired {len(repaired)}: {path.relative_to(APP)}',
                  flush=True)
    if repaired:
        print(f'[+] Lowered macOS minimum to {MACOS_FLOOR} on '
              f'{len(repaired)} binaries: ' + ', '.join(repaired))


def install_macos_icon_stack():
    """Compile the mobile `.icon` document into the bundle's macOS icon stack.

    A legacy `.icns` is one flat bitmap: macOS 26 Tahoe can only offer Clear,
    Dark and Tinted for an icon that ships as a compiled asset catalog. The
    mobile app already authors its icon as an Icon Composer document, so the
    same source is compiled here with actool for the macosx platform and the
    resulting `Assets.car` + `CFBundleIconName` are what the Dock reads. The
    `.icns` fallback (replaced with actool's macOS render when it emits one)
    still serves macOS 14/15, which know nothing about icon stacks.
    """
    resources = APP / 'Contents/Resources'
    if not resources.is_dir():
        raise RuntimeError(f'Missing macOS bundle resources directory: {resources}')
    with tempfile.TemporaryDirectory() as directory:
        out = Path(directory) / 'icon-out'
        out.mkdir()
        partial = out / 'AppIcon-partial.plist'
        # The document declares macOS support (see src/qt/APP_ICON.md); actool
        # refuses to emit macOS renditions from an iOS-only icon otherwise. It
        # is passed as a sibling of the catalog on purpose: actool does not
        # discover Icon Composer documents inside an .xcassets.
        try:
            run('xcrun', '--sdk', 'macosx', 'actool',
                '--compile', out,
                '--platform', 'macosx',
                '--minimum-deployment-target', '14.4',
                '--app-icon', ICON_NAME,
                '--product-type', 'com.apple.product-type.application',
                '--target-device', 'mac',
                '--output-partial-info-plist', partial,
                '--notices', '--warnings',
                ICON_CATALOG, ICON_SOURCE)
        except subprocess.CalledProcessError as exc:
            print('[!] actool could not compile the macOS icon stack (Xcode 26 '
                  'required); falling back to the bundled .icns.', flush=True)
            return
        car = out / 'Assets.car'
        if not car.is_file() or car.stat().st_size == 0:
            print('[!] actool did not emit Assets.car; falling back to the '
                  'bundled .icns.', flush=True)
            return
        shutil.copy2(car, resources / 'Assets.car')
        # actool also renders the light appearance as an .icns for pre-Tahoe
        # macOS; install it under the name Info.plist already points at.
        actool_icns = out / 'AppIcon.icns'
        plist = APP / 'Contents/Info.plist'
        data = plistlib.loads(plist.read_bytes())
        icon_file = data.get('CFBundleIconFile', 'mobile_icon.icns')
        if actool_icns.is_file():
            shutil.copy2(actool_icns, resources / icon_file)
        data['CFBundleIconName'] = ICON_NAME
        plist.write_bytes(plistlib.dumps(data))
    print('[+] macOS icon stack: Assets.car + CFBundleIconName installed')


def main():
    # Binary wheels (FFmpeg/PyAV and friends) can flatten ARM-only SSL/zstd
    # codecs into the bundle root. Python's own universal libraries must serve
    # Python's extensions there.
    frameworks = APP / 'Contents/Frameworks'
    for name in ['libssl.3.dylib', 'libcrypto.3.dylib', 'libzstd.1.dylib']:
        source = Path(sys.base_prefix) / 'lib' / name
        if not source.exists():
            raise RuntimeError(f'Missing universal Python dependency: {source}')
        target = frameworks / name
        if target.is_symlink():
            target.unlink()
        shutil.copy2(source, target)
        set_dylib_dependency_paths(str(target), '@loader_path')
        sign_binary(str(target), None, None)
    # Read application version without importing the application.
    # ``src/version.py`` imports ``src.beta_channel``, so the repo root must be
    # importable when it is exec'd (the script's own dir is ``tools/``).
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    namespace = {}
    exec((ROOT / 'src/version.py').read_text(), namespace)
    plist = APP / 'Contents/Info.plist'
    data = plistlib.loads(plist.read_bytes())
    data.update(CFBundleShortVersionString=namespace['App_Version'],
                CFBundleVersion=namespace['App_Version'], LSMinimumSystemVersion='14.4')
    plist.write_bytes(plistlib.dumps(data))
    enforce_macos_floor()
    install_macos_icon_stack()
    run('codesign', '--force', '--sign', '-', APP)
    validation = subprocess.run([sys.executable, str(ROOT / 'tools/validate_macos.py'),
                                 str(APP)], capture_output=True, text=True)
    # Preserve the actual findings even when validation fails; check_output
    # hid its JSON in CalledProcessError.output and left CI with no diagnosis.
    (DIST / 'macOS-validation.json').write_text(validation.stdout)
    (DIST / 'macOS-validation.stderr.log').write_text(validation.stderr)
    print(validation.stdout, end='', flush=True)
    print(validation.stderr, end='', file=sys.stderr, flush=True)
    validation.check_returncode()
    json.loads(validation.stdout)
    archive = DIST / 'GoldenNugget-macOS-Universal.zip'
    run('ditto', '-c', '-k', '--keepParent', APP, archive)
    dmg = DIST / 'GoldenNugget-macOS-Universal2.dmg'
    with tempfile.TemporaryDirectory() as directory:
        staging = Path(directory) / 'staging'
        staging.mkdir()
        run('ditto', APP, staging / 'GoldenNugget.app')
        (staging / 'Applications').symlink_to('/Applications')
        (staging / 'README.txt').write_text(
            'GoldenNugget — macOS 14.4 Sonoma or later.\n'
            'Universal2: Intel and Apple Silicon.\n'
            'Drag GoldenNugget.app into Applications.\n'
            'Ad-hoc signed; not notarized.\n')
        shutil.copy2(ROOT / 'src/qt/dmg_icon.icns', staging / '.VolumeIcon.icns')
        # hdiutil create has no -icon option. Set the custom icon flag on a
        # writable volume before converting it to the compressed final image.
        writable = Path(directory) / 'writable.dmg'
        run('hdiutil', 'create', '-ov', '-volname', 'GoldenNugget Universal2',
            '-srcfolder', staging, '-fs', 'HFS+', '-format', 'UDRW', writable)
        mounted = Path(directory) / 'mounted'
        mounted.mkdir()
        run('hdiutil', 'attach', '-nobrowse', '-mountpoint', mounted, writable)
        try:
            run('xcrun', 'SetFile', '-a', 'C', mounted)
        finally:
            run('hdiutil', 'detach', mounted)
        run('hdiutil', 'convert', writable, '-ov', '-format', 'UDZO', '-o', dmg)
        run('hdiutil', 'verify', dmg)
        run('hdiutil', 'attach', '-readonly', '-nobrowse', '-mountpoint', mounted, dmg)
        try:
            if not (mounted / 'GoldenNugget.app').is_dir() or (mounted / 'GoldenNugget.app').is_symlink():
                raise RuntimeError('DMG does not contain a real app bundle')
            run('codesign', '--verify', '--deep', '--strict', mounted / 'GoldenNugget.app')
        finally:
            run('hdiutil', 'detach', mounted)
    (DIST / 'SHA256SUMS-macOS.txt').write_text(''.join(
        f'{hashlib.file_digest(p.open("rb"), "sha256").hexdigest()}  {p.name}\n'
        for p in [archive, dmg]))


if __name__ == '__main__':
    main()
