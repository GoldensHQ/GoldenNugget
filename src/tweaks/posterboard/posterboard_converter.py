"""
Posterbread converter.
It's there because apple broke depth on all not clownfish CA wallpapers (mercury still fine)
based on pure IO. do not change it if not needed. 
"""
import os, plistlib, re, shutil, zipfile

MODERN_CONTENT_VERSION, DEFAULT_MAX_ADAPTIVE_TIME_MULTIPLIER = 1.01, 2.0
CLOWNFISH_FAMILY, MERCURY_FAMILY = "Clownfish", "Mercury"
DEFAULT_SCREEN, DEFAULT_ASSET_ID = (393, 852, 3), "7420"
DEFAULT_SCREEN_CLASS = "393w-852h@3x~iphone"
MERCURY_PROVIDER = "com.apple.MercuryPoster"
REPACK_FAMILIES = frozenset({"Marble", "Lavender"})
ACTION_KEEP, ACTION_REPACK, ACTION_SKIP = "keep", "repack", "skip"

class ConversionError(Exception):
    pass

def parse_logical_screen_class(value):
    m = re.match(r"^(\d+)w-(\d+)h@(\d+)x", str(value or ""))
    return tuple(map(int, m.groups())) if m else None

def plane_role(path):
    tokens = [t for t in re.split(r"[^a-z]+", os.path.basename(path).lower().removesuffix(".ca")) if t]
    for keys, role in ((("foreground", "fg"), "Foreground"), (("floating", "fl"), "Floating"), (("background", "bg"), "Background")):
        if any(k in tokens for k in keys):
            return role
    return None

def _get_attr(tag, name):
    m = re.search(rf'\b{name}="([^"]*)"', tag)
    return m.group(1) if m else None

def _set_attr(tag, name, value):
    pat = rf'\b{name}="[^"]*"'
    if re.search(pat, tag):
        return re.sub(pat, f'{name}="{value}"', tag, count=1)
    end = tag.rfind(">")
    return tag[:end] + f' {name}="{value}"' + tag[end:]

def _read_text(path):
    with open(path, encoding="utf-8", errors="ignore") as f:
        return f.read()

def _write_text(path, text):
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)

# these ops and scripts make WallpaperKit trap, and a trap kills depth for every wallpaper
_UNSUPPORTED_CAML_RE = re.compile(r"<LKStateAddElement\b|<LKStateRemoveElement\b|\bCAMeshTransform\b|(?:^|[\s\"])meshTransform\s*=")
_SCRIPT_OBJECT_RE = re.compile(r"<scriptObject\b[^>]*?/\s*>|<scriptObject\b[^>]*?>.*?</scriptObject>", re.DOTALL)
_IMAGE_EXTENSIONS = (".png", ".jpg", ".jpeg", ".heic", ".heif")
_LAYER_TAG_RE = re.compile(r"<(/?)CALayer\b([^>]*?)(/?)>")

_FLAT_PLANE_CAML = """<?xml version="1.0" encoding="UTF-8"?><caml xmlns="http://www.apple.com/CoreAnimation/1.0"><CALayer id="{role}" allowsEdgeAntialiasing="1" allowsGroupOpacity="1" bounds="0 0 {width:g} {height:g}" contentsFormat="RGBA8" cornerCurve="circular" geometryFlipped="1" hidden="0" name="Root Layer" position="{cx:g} {cy:g}"><sublayers><CALayer allowsEdgeAntialiasing="1" allowsGroupOpacity="1" bounds="0 0 {width:g} {height:g}" contentsFormat="RGBA8" cornerCurve="circular" name="{image}" position="{cx:g} {cy:g}"><contents type="CGImage" src="assets/{image}"/></CALayer></sublayers></CALayer></caml>"""
_EMPTY_PLANE_CAML = """<?xml version="1.0" encoding="UTF-8"?><caml xmlns="http://www.apple.com/CoreAnimation/1.0"><CALayer id="{role}" allowsEdgeAntialiasing="1" allowsGroupOpacity="1" bounds="0 0 {width:g} {height:g}" contentsFormat="RGBA8" cornerCurve="circular" geometryFlipped="0" hidden="0" name="{role}" position="{cx:g} {cy:g}"/></caml>"""

def _has_unsupported_caml(text):
    return bool(_UNSUPPORTED_CAML_RE.search(text))

def strip_scripts(text):
    return _SCRIPT_OBJECT_RE.sub("", text)

def _xml_attr(value):
    return value.replace("&", "&amp;").replace('"', "&quot;").replace("<", "&lt;").replace(">", "&gt;")

def _pick_plane_image(plane_dir):
    assets = os.path.join(plane_dir, "assets")
    if not os.path.isdir(assets):
        return None
    images = [(os.path.getsize(os.path.join(assets, n)), n) for n in os.listdir(assets)
              if n.lower().endswith(_IMAGE_EXTENSIONS) and os.path.isfile(os.path.join(assets, n))]
    return max(images)[1] if images else None

def _flatten_plane(role, plane_dir, width=393.0, height=852.0):
    image = _pick_plane_image(plane_dir)
    template = _FLAT_PLANE_CAML if image else _EMPTY_PLANE_CAML
    return template.format(role=role, image=_xml_attr(image or ""), width=width, height=height, cx=width / 2.0, cy=height / 2.0)

def _rgb(value):
    parts = value.split()
    if len(parts) < 3:
        return None
    try:
        return tuple(int(round(max(0.0, min(1.0, float(p))) * 255)) for p in parts[:3])
    except ValueError:
        return None

def _bg_match(text):
    # the visible backgroundColor attribute wins over the root element
    for pattern in (r'backgroundColor="([^"]+)"', r'<backgroundColor\b[^>]*\bvalue="([^"]+)"'):
        found = [m for m in re.finditer(pattern, text) if _rgb(m.group(1))]
        if found:
            return found[-1]
    return None

def _inject_contents(text, image):
    # a solid-only plane has no CGImage, and depth force-unwraps it
    tag = f'<contents type="CGImage" src="assets/{_xml_attr(image)}"/>'
    chosen = _bg_match(text)
    layers = list(_LAYER_TAG_RE.finditer(text))
    opened = [m for m in layers if not m.group(1)]
    def expand(m):
        return text[:m.start()] + m.group(0)[:-2] + ">" + tag + "</CALayer>" + text[m.end():]
    if chosen is None:
        closed = [m for m in opened if m.group(3) == "/"]
        return expand(closed[-1]) if closed else text
    for m in opened:
        if m.start() <= chosen.start() < m.end():
            if m.group(3) == "/":
                return expand(m)
            return text[:m.end()] + tag + text[m.end():]
    stack = []
    for m in layers:
        if m.start() > chosen.start():
            break
        if m.group(1):
            stack and stack.pop()
        elif m.group(3) != "/":
            stack.append(m)
    if not stack:
        return text
    end = stack[-1].end()
    return text[:end] + tag + text[end:]

def ensure_background_image(plane_dir, role, doc_width, doc_height):
    main_caml = os.path.join(plane_dir, "main.caml")
    if not os.path.isfile(main_caml):
        return None
    text = _read_text(main_caml)
    chosen = None if "<contents" in text else _bg_match(text)
    if chosen is None:
        return None
    image = f"solid_{role.lower()}.png"
    assets = os.path.join(plane_dir, "assets")
    os.makedirs(assets, exist_ok=True)
    from PIL import Image
    Image.new("RGB", (max(1, int(round(doc_width))), max(1, int(round(doc_height)))), _rgb(chosen.group(1))).save(os.path.join(assets, image))
    rewritten = _inject_contents(text, image)
    if rewritten == text:
        return None
    _write_text(main_caml, rewritten)
    return main_caml

def flatten_unsupported_planes(descriptor_dir):
    wallpaper_dir = _find_wallpaper_dir(descriptor_dir)
    if not wallpaper_dir:
        return []
    data = _read_plist(os.path.join(wallpaper_dir, "Wallpaper.plist"))
    width, height, _scale = parse_logical_screen_class(data.get("logicalScreenClass")) or DEFAULT_SCREEN
    written = []
    for plane_dir in _plane_dirs(wallpaper_dir):
        role, main_caml = plane_role(plane_dir), os.path.join(plane_dir, "main.caml")
        if not role or not os.path.isfile(main_caml):
            continue
        original = _read_text(main_caml)
        text = strip_scripts(original)
        if _has_unsupported_caml(text):
            _write_text(main_caml, _flatten_plane(role, plane_dir, width, height))
            written.append(main_caml)
        elif text != original:
            _write_text(main_caml, text)
            written.append(main_caml)
    return written

def _plane_dirs(wallpaper_dir):
    return [os.path.join(wallpaper_dir, n) for n in sorted(os.listdir(wallpaper_dir))
            if n.endswith(".ca") and os.path.isdir(os.path.join(wallpaper_dir, n))]

def _read_plist(path):
    try:
        with open(path, "rb") as f:
            data = plistlib.load(f)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}

def _write_plist(path, data):
    with open(path, "wb") as f:
        plistlib.dump(data, f, fmt=plistlib.FMT_BINARY)

def _wallpaper_bundles(contents_dir):
    try:
        names = sorted(os.listdir(contents_dir))
    except OSError:
        return []
    return [os.path.join(contents_dir, n) for n in names
            if n.lower().endswith((".wallpaper", ".iphone")) and os.path.isdir(os.path.join(contents_dir, n))]

def _find_wallpaper_dir(descriptor_dir):
    versions = os.path.join(descriptor_dir, "versions")
    if not os.path.isdir(versions):
        return None
    for version in sorted(os.listdir(versions)):
        contents = os.path.join(versions, version, "contents")
        bundles = _wallpaper_bundles(contents) if os.path.isdir(contents) else []
        if bundles:
            return bundles[0]
    return None

def _is_clownfish_bundle(path):
    name = os.path.basename(path).lower()
    return name.endswith(".wallpaper") and ".clownfish-" in name

def _bundle_plist(wallpaper_dir):
    return _read_plist(os.path.join(wallpaper_dir, "Wallpaper.plist"))

def _logical_screen_class(data, screen=None):
    value = str(data.get("logicalScreenClass") or "").strip()
    if value:
        return value
    if screen:
        width, height, scale = screen
        return f"{width}w-{height}h@{scale}x~iphone"
    return DEFAULT_SCREEN_CLASS

def _asset_id(data):
    assets = (data.get("assets") or {}).get("lockAndHome") or {}
    variant = None
    if isinstance(assets, dict):
        variant = assets.get("default") or next(iter(assets.values()), {})
    if isinstance(variant, dict) and variant.get("identifier") is not None:
        return str(variant["identifier"])
    if data.get("identifier") is not None:
        return str(data["identifier"])
    return DEFAULT_ASSET_ID

def _clownfish_bundle_name(wallpaper_dir, screen=None):
    data = _bundle_plist(wallpaper_dir)
    return f"{_asset_id(data)}.{CLOWNFISH_FAMILY}-{_logical_screen_class(data, screen)}.wallpaper"

def _screen_label(wallpaper_dir, screen=None):
    data = _bundle_plist(wallpaper_dir)
    width, height, scale = parse_logical_screen_class(data.get("logicalScreenClass")) or screen or DEFAULT_SCREEN
    return f"{width}x{height}@{scale}x"

def wallpaper_family(descriptor_dir):
    wallpaper_dir = _find_wallpaper_dir(descriptor_dir)
    family = _bundle_plist(wallpaper_dir).get("family") if wallpaper_dir else None
    return str(family) if family is not None else None

def is_mercury(descriptor_dir):
    if MERCURY_PROVIDER in descriptor_dir.replace(os.sep, "/"):
        return True
    family = wallpaper_family(descriptor_dir)
    return family is not None and family.lower() == MERCURY_FAMILY.lower()

def is_legacy_descriptor(descriptor_dir):
    wallpaper_dir = _find_wallpaper_dir(descriptor_dir)
    return bool(wallpaper_dir) and not _is_clownfish_bundle(wallpaper_dir)

def legacy_families(tendie_path):
    bundles = {}
    with zipfile.ZipFile(tendie_path) as archive:
        for name in archive.namelist():
            normalized = name.replace("\\", "/")
            if "__macosx/" in normalized.lower() or os.path.basename(normalized).startswith("._"):
                continue
            parts = normalized.split("/")
            cut = next((i for i, p in enumerate(parts) if p.lower().endswith((".wallpaper", ".iphone"))), None)
            if cut is None:
                continue
            bundle = "/".join(parts[:cut + 1])
            bundles.setdefault(bundle, None)
            if "/".join(parts[cut + 1:]) == "Wallpaper.plist":
                bundles[bundle] = archive.read(name)
    families, seen = [], set()
    for bundle, raw in sorted(bundles.items()):
        base = bundle.rsplit("/", 1)[-1]
        if ".clownfish-" in base.lower():
            continue
        family = ""
        if raw:
            try:
                family = str(plistlib.loads(raw).get("family") or "")
            except Exception:
                family = ""
        if family.lower() == MERCURY_FAMILY.lower():
            continue
        label = family or base
        if label not in seen:
            seen.add(label)
            families.append(label)
    return families

def conversion_action(descriptor_dir, repack_families=REPACK_FAMILIES):
    if is_mercury(descriptor_dir):
        return ACTION_SKIP
    if not is_legacy_descriptor(descriptor_dir):
        return ACTION_KEEP
    return ACTION_REPACK if wallpaper_family(descriptor_dir) in repack_families else ACTION_KEEP

def _update_userinfo(contents_dir, bundle_name):
    path = os.path.join(contents_dir, "com.apple.posterkit.provider.contents.userInfo")
    if not os.path.isfile(path):
        return None
    data = _read_plist(path)
    if not data or data.get("wallpaperRepresentingFileName") == bundle_name:
        return None
    data["wallpaperRepresentingFileName"] = bundle_name
    _write_plist(path, data)
    return path

def iter_descriptor_dirs(root):
    for dirpath, dirnames, _files in os.walk(root):
        dirnames[:] = [d for d in dirnames if d.lower() != "__macosx"]
        if os.path.basename(dirpath) == "versions":
            descriptor_dir = os.path.dirname(dirpath)
            if _find_wallpaper_dir(descriptor_dir):
                yield descriptor_dir
            dirnames[:] = []

def convert_descriptor(descriptor_dir, screen=None, max_multiplier=DEFAULT_MAX_ADAPTIVE_TIME_MULTIPLIER):
    versions = os.path.join(descriptor_dir, "versions")
    if not os.path.isdir(versions):
        raise ConversionError(f"{descriptor_dir} has no versions folder")
    converted, changed_files = None, []
    for version in sorted(os.listdir(versions)):
        contents = os.path.join(versions, version, "contents")
        bundles = _wallpaper_bundles(contents) if os.path.isdir(contents) else []
        if not bundles:
            continue
        chosen = next((b for b in bundles if _is_clownfish_bundle(b)), None)
        if chosen is None:
            source = bundles[0]
            target = os.path.join(contents, _clownfish_bundle_name(source, screen))
            if os.path.abspath(source) != os.path.abspath(target):
                if os.path.exists(target):
                    shutil.rmtree(target)
                os.rename(source, target)
            chosen = target
        userinfo = _update_userinfo(contents, os.path.basename(chosen))
        if userinfo:
            changed_files.append(userinfo)
        for dirpath, _dirs, names in os.walk(chosen):
            changed_files.extend(os.path.join(dirpath, n) for n in sorted(names))
        if converted is None:
            converted = chosen
    if converted is None:
        raise ConversionError(f"{descriptor_dir} has no wallpaper folder")
    return {
        "descriptor": descriptor_dir,
        "wallpaper": os.path.basename(converted),
        "screen": _screen_label(converted, screen),
        "planes": [plane_role(p) for p in _plane_dirs(converted) if plane_role(p)],
        "changed_files": changed_files,
    }

def convert_tree(root, screen=None, max_multiplier=DEFAULT_MAX_ADAPTIVE_TIME_MULTIPLIER, dry_run=False):
    results = []
    for descriptor_dir in iter_descriptor_dirs(root):
        if is_mercury(descriptor_dir) or not is_legacy_descriptor(descriptor_dir):
            continue
        if not dry_run:
            results.append(convert_descriptor(descriptor_dir, screen, max_multiplier))
            continue
        wallpaper_dir = _find_wallpaper_dir(descriptor_dir)
        results.append({
            "descriptor": descriptor_dir,
            "wallpaper": _clownfish_bundle_name(wallpaper_dir, screen),
            "screen": _screen_label(wallpaper_dir, screen),
            "planes": [plane_role(p) for p in _plane_dirs(wallpaper_dir)],
            "dry_run": True,
        })
    return results

def rename_descriptors_to_skeleton(root):
    results = []
    for descriptor_dir in iter_descriptor_dirs(root):
        wallpaper_dir = _find_wallpaper_dir(descriptor_dir)
        family = wallpaper_family(descriptor_dir)
        if not wallpaper_dir:
            continue
        if not _is_clownfish_bundle(wallpaper_dir) and (not family or family.lower() != CLOWNFISH_FAMILY.lower()):
            continue
        summary = convert_descriptor(descriptor_dir)
        results.append({"descriptor": descriptor_dir, "wallpaper": summary["wallpaper"], "planes": summary["planes"]})
    return results

def main(argv=None):
    import argparse, tempfile
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("input", help=".tendies file or extracted directory")
    parser.add_argument("--out", help="output .tendies or directory (default: <input>.converted.tendies)")
    parser.add_argument("--screen", help="override target screen, e.g. 393x852@3")
    parser.add_argument("--max-multiplier", type=float, default=DEFAULT_MAX_ADAPTIVE_TIME_MULTIPLIER)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    screen = parse_logical_screen_class(args.screen) if args.screen else None
    if args.screen and not screen:
        raise ValueError(f"expected WxH@S (e.g. 393x852@3), got {args.screen!r}")
    is_zip = os.path.isfile(args.input) and zipfile.is_zipfile(args.input)
    work = tempfile.mkdtemp(prefix="gn_convert_")
    source_dir = args.input
    try:
        if is_zip:
            source_dir = work
            with zipfile.ZipFile(args.input) as archive:
                from src.controllers.archive_safety import checked_members
                checked_members(archive)
                archive.extractall(work)
        results = convert_tree(source_dir, screen, args.max_multiplier, args.dry_run)
        for item in results:
            print(f"{'[dry] ' if args.dry_run else ''}{item['wallpaper']} -> {item.get('screen', '?')} planes={item.get('planes')}")
        if not results:
            print("No legacy wallpaper found (nothing to do).")
            return 0
        if args.dry_run:
            return 0
        out = args.out
        if not out:
            if is_zip:
                out = os.path.splitext(args.input)[0] + ".converted.tendies"
            else:
                print("Converted in place.")
                return 0
        if out.endswith(".tendies"):
            with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
                for dirpath, _dirs, names in os.walk(source_dir):
                    for name in names:
                        full = os.path.join(dirpath, name)
                        archive.write(full, os.path.relpath(full, source_dir))
        else:
            shutil.copytree(source_dir, out, dirs_exist_ok=True)
        print(f"Wrote {out}")
        return 0
    finally:
        shutil.rmtree(work, ignore_errors=True)

if __name__ == "__main__":
    raise SystemExit(main())
