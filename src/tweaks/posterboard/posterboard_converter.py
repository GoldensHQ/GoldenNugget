"""Convert legacy PosterBoard wallpapers to the iOS 27 Clownfish layout.

iOS 27 builds the Depth effect only for the modern Clownfish wallpaper layout.
Older packages ship their wallpaper folder under an arbitrary name (a
third-party ``.tendies`` or an older Apple family such as Marble/Lavender),
which keeps PosterKit from building the floating depth layer.

The conversion renames the wallpaper folder inside every version's
``contents`` directory to the stock ``<assetId>.Clownfish-<screen>.wallpaper``
name and updates ``wallpaperRepresentingFileName`` in the matching
``com.apple.posterkit.provider.contents.userInfo`` plist so the descriptor
still points at the renamed folder. The package assets are left untouched.
Mercury posters use a different layout and are never converted.

A package counts as legacy while its wallpaper folder is not already named
with the Clownfish family. Everything is pure file I/O.
"""
import os
import plistlib
import re
import shutil
import zipfile
from functools import lru_cache

MODERN_CONTENT_VERSION = 1.01
DEFAULT_MAX_ADAPTIVE_TIME_MULTIPLIER = 2.0

CLOWNFISH_FAMILY = "Clownfish"
DEFAULT_SCREEN = (393, 852, 3)
DEFAULT_ASSET_ID = "7420"
DEFAULT_SCREEN_CLASS = "393w-852h@3x~iphone"

MERCURY_PROVIDER = "com.apple.MercuryPoster"
MERCURY_FAMILY = "Mercury"
REPACK_FAMILIES = frozenset({"Marble", "Lavender"})

ACTION_KEEP = "keep"
ACTION_REPACK = "repack"
ACTION_SKIP = "skip"

LOGICAL_SCREEN_RE = re.compile(r"^(\d+)w-(\d+)h@(\d+)x")

class ConversionError(Exception):
    """Raised when a legacy descriptor cannot be modernized."""


class ConversionStageError(ConversionError):
    def __init__(self, descriptor, stage, cause):
        self.descriptor, self.stage = descriptor, stage
        super().__init__(f"{stage} failed for {descriptor}: {cause}")


def _conversion_stage(descriptor, stage, operation, *args):
    """Keep the conservative conversion order and expose the failing stage."""
    try:
        return operation(*args)
    except Exception as exc:
        raise ConversionStageError(descriptor, stage, exc) from exc


def parse_logical_screen_class(value) -> "tuple[int, int, int] | None":
    """``"390w-844h@3x~iphone"`` -> ``(390, 844, 3)`` (``None`` when unparsable)."""
    match = LOGICAL_SCREEN_RE.match(str(value or ""))
    if not match:
        return None
    width, height, scale = (int(x) for x in match.groups())
    return width, height, scale


def plane_role(path_name: str) -> "str | None":
    """Map a plane folder name to ``Background``/``Floating``/``Foreground``."""
    name = os.path.basename(path_name).lower()
    if name.endswith(".ca"):
        name = name[:-3]
    tokens = [t for t in re.split(r"[^a-z]+", name) if t]
    if "foreground" in tokens or "fg" in tokens:
        return "Foreground"
    if "floating" in tokens or "fl" in tokens:
        return "Floating"
    if "background" in tokens or "bg" in tokens:
        return "Background"
    return None


@lru_cache(maxsize=32)
def _attr_regex(name: str) -> "re.Pattern[str]":
    return re.compile(rf'\b{name}="([^"]*)"')


def _get_attr(tag: str, name: str) -> "str | None":
    match = _attr_regex(name).search(tag)
    return match.group(1) if match else None


def _set_attr(tag: str, name: str, value: str) -> str:
    pattern = _attr_regex(name)
    if pattern.search(tag):
        return pattern.sub(f'{name}="{value}"', tag, count=1)
    end = tag.rfind(">")
    return tag[:end] + f' {name}="{value}"' + tag[end:]


def _read_text(path: str) -> str:
    with open(path, encoding="utf-8", errors="ignore") as handle:
        return handle.read()


def _write_text(path: str, text: str) -> None:
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)


# CAML state operations the depth renderer traps on (EXC_BREAKPOINT inside
# WallpaperKit, which trips the CollectionsPoster crash cooldown and kills
# snapshots/Depth for *every* wallpaper). ``LKStateAddElement`` builds a layer
# tree at state-apply time and ``CAMeshTransform``/``meshTransform`` carries a
# mesh value the renderer cannot decode; neither appears in any working stock or
# repacked descriptor. A plane that uses them is flattened to a static image.
_UNSUPPORTED_CAML_RE = re.compile(
    r"<LKStateAddElement\b|<LKStateRemoveElement\b|\bCAMeshTransform\b"
    r"|(?:^|[\s\"])meshTransform\s*=")

# External JavaScript ``<scriptObject src="...">`` nodes make WallpaperKit's
# ``WKPlatformPackageView`` trap (EXC_BREAKPOINT) as soon as the poster renders,
# which trips the CollectionsPoster crash cooldown and kills snapshots/Depth for
# every wallpaper. The working stock Clownfish and Odyssey descriptors carry only
# an empty ``<scriptComponents/>``, so the node is stripped on import too (the
# same rule the rebuild path uses).
_SCRIPT_OBJECT_RE = re.compile(
    r"<scriptObject\b[^>]*?/\s*>|<scriptObject\b[^>]*?>.*?</scriptObject>",
    re.DOTALL)

_IMAGE_EXTENSIONS = (".png", ".jpg", ".jpeg", ".heic", ".heif")

# A flattened plane is a single full-screen image layer in the document space.
_FLAT_PLANE_CAML = """<?xml version="1.0" encoding="UTF-8"?>

<caml xmlns="http://www.apple.com/CoreAnimation/1.0">
  <CALayer id="{role}" allowsEdgeAntialiasing="1" allowsGroupOpacity="1" bounds="0 0 {width:g} {height:g}" contentsFormat="RGBA8" cornerCurve="circular" geometryFlipped="1" hidden="0" name="Root Layer" position="{cx:g} {cy:g}">
    <sublayers>
      <CALayer allowsEdgeAntialiasing="1" allowsGroupOpacity="1" bounds="0 0 {width:g} {height:g}" contentsFormat="RGBA8" cornerCurve="circular" name="{image}" position="{cx:g} {cy:g}">
        <contents type="CGImage" src="assets/{image}"/>
      </CALayer>
    </sublayers>
  </CALayer>
</caml>
"""

_EMPTY_PLANE_CAML = """<?xml version="1.0" encoding="UTF-8"?>

<caml xmlns="http://www.apple.com/CoreAnimation/1.0">
  <CALayer id="{role}" allowsEdgeAntialiasing="1" allowsGroupOpacity="1" bounds="0 0 {width:g} {height:g}" contentsFormat="RGBA8" cornerCurve="circular" geometryFlipped="0" hidden="0" name="{role}" position="{cx:g} {cy:g}"/>
</caml>
"""


def _has_unsupported_caml(text: str) -> bool:
    """Whether a plane's CAML uses a state op that makes WallpaperKit trap."""
    return bool(_UNSUPPORTED_CAML_RE.search(text))


def strip_scripts(text: str) -> str:
    """Drop external ``<scriptObject>`` nodes from a plane's ``main.caml``."""
    return _SCRIPT_OBJECT_RE.sub("", text)


def _has_external_script(text: str) -> bool:
    return bool(_SCRIPT_OBJECT_RE.search(text))


def _xml_attr(value: str) -> str:
    return (value.replace("&", "&amp;").replace('"', "&quot;")
            .replace("<", "&lt;").replace(">", "&gt;"))


def _pick_plane_image(plane_dir: str) -> "str | None":
    """Largest image asset in a plane, used as the flattened static frame."""
    assets = os.path.join(plane_dir, "assets")
    if not os.path.isdir(assets):
        return None
    candidates = [
        (os.path.getsize(os.path.join(assets, name)), name)
        for name in os.listdir(assets)
        if (name.lower().endswith(_IMAGE_EXTENSIONS)
            and os.path.isfile(os.path.join(assets, name)))
    ]
    if not candidates:
        return None
    return max(candidates)[1]


def _flatten_plane(role: str, plane_dir: str,
                   width: float = 393.0, height: float = 852.0) -> str:
    """Build a static single-image CAML for a plane with unsupported states."""
    image = _pick_plane_image(plane_dir)
    if not image:
        return _EMPTY_PLANE_CAML.format(
            role=role, width=width, height=height,
            cx=width / 2.0, cy=height / 2.0)
    return _FLAT_PLANE_CAML.format(
        role=role, image=_xml_attr(image), width=width, height=height,
        cx=width / 2.0, cy=height / 2.0)


# A plane that paints only a solid ``backgroundColor`` ships no ``<contents>``
# image. WallpaperKit's depth renderer force-unwraps the published Background
# layer's image and traps (``EXC_BREAKPOINT``) when it is missing — every working
# stock and repacked Clownfish background carries a real ``CGImage``. The solid
# fill is rendered to a PNG and injected so the plane always has one.
def _rgb_from_components(value: str) -> "tuple[int, int, int] | None":
    parts = value.split()
    if len(parts) < 3:
        return None
    try:
        channels = [max(0.0, min(1.0, float(part))) for part in parts[:3]]
    except ValueError:
        return None
    return tuple(int(round(channel * 255)) for channel in channels)


def _chosen_background_match(text: str):
    """The ``backgroundColor`` ``_solid_background_color`` paints, as a match.

    A sublayer's ``backgroundColor`` attribute — the visible fill — wins over a
    ``<backgroundColor>`` element, which the source often leaves at opacity 0 on
    the root. Letting the element pattern run last made the invisible root
    placeholder win and put the fill image on the root layer, which renders
    blank on device. Within each form the last parsable match wins (later in
    document order = visually on top). Returning the match (not just the RGB)
    lets injection land on that layer instead of a different one.
    """
    chosen = None
    for match in re.finditer(r'backgroundColor="([^"]+)"', text):
        if _rgb_from_components(match.group(1)):
            chosen = match
    if chosen is not None:
        return chosen
    for match in re.finditer(r'<backgroundColor\b[^>]*\bvalue="([^"]+)"', text):
        if _rgb_from_components(match.group(1)):
            chosen = match
    return chosen


def _solid_background_color(text: str) -> "tuple[int, int, int] | None":
    """The topmost opaque solid color in a plane's CAML, if any.

    A sublayer's ``backgroundColor`` attribute (the visible fill) wins over the
    root's ``<backgroundColor>`` element, which the source often leaves at
    opacity 0. Within each form the last match wins (later in document
    order = visually on top).
    """
    match = _chosen_background_match(text)
    if match is None:
        return None
    return _rgb_from_components(match.group(1))


_LAYER_TAG_RE = re.compile(r"<(/?)CALayer\b([^>]*?)(/?)>")


def _contents_tag(image: str) -> str:
    return (f'<contents type="CGImage" '
            f'src="assets/{_xml_attr(image)}"/>')


def _expand_self_closing(text: str, match, contents: str) -> str:
    head = match.group(0)[:-2]  # drop the trailing "/>"
    injected = f"{head}>{contents}</CALayer>"
    return text[:match.start()] + injected + text[match.end():]


def _inject_contents(text: str, image: str) -> str:
    """Give the layer that holds the chosen fill a real CGImage.

    The color and the tag used to be chosen independently: the color was the
    last ``backgroundColor``, while the image always went into the last
    self-closing ``<CALayer/>``. A later empty layer then received the fill
    image and the colored layer stayed empty. A document with one self-closing
    layer is unchanged.
    """
    contents = _contents_tag(image)
    chosen = _chosen_background_match(text)
    if chosen is None:
        matches = [match for match in _LAYER_TAG_RE.finditer(text)
                   if not match.group(1) and match.group(3) == "/"]
        if not matches:
            return text
        return _expand_self_closing(text, matches[-1], contents)

    for match in _LAYER_TAG_RE.finditer(text):
        if match.group(1):
            continue
        if match.start() <= chosen.start() < match.end():
            if match.group(3) == "/":
                return _expand_self_closing(text, match, contents)
            return text[:match.end()] + contents + text[match.end():]

    # A ``<backgroundColor>`` element sits inside its layer, after the open tag.
    owner = None
    stack = []
    for match in _LAYER_TAG_RE.finditer(text):
        if match.start() > chosen.start():
            break
        if match.group(1):
            if stack:
                stack.pop()
            continue
        if match.group(3) == "/":
            continue
        stack.append(match)
        owner = match
    if owner is None:
        return text
    return text[:owner.end()] + contents + text[owner.end():]


def ensure_background_image(plane_dir: str, role: str,
                            doc_width: float, doc_height: float) -> "str | None":
    """Render a color-only plane's fill to a PNG and publish it as its image.

    Returns the rewritten ``main.caml`` path, or ``None`` when the plane already
    carries a ``<contents>`` image or paints no solid color.
    """
    main_caml = os.path.join(plane_dir, "main.caml")
    if not os.path.isfile(main_caml):
        return None
    text = _read_text(main_caml)
    if "<contents" in text:
        return None
    color = _solid_background_color(text)
    if color is None:
        return None
    image = f"solid_{role.lower()}.png"
    assets = os.path.join(plane_dir, "assets")
    os.makedirs(assets, exist_ok=True)
    from PIL import Image
    Image.new(
        "RGB",
        (max(1, int(round(doc_width))), max(1, int(round(doc_height)))),
        color,
    ).save(os.path.join(assets, image))
    rewritten = _inject_contents(text, image)
    if rewritten == text:
        return None
    _write_text(main_caml, rewritten)
    return main_caml


def flatten_unsupported_planes(descriptor_dir: str) -> "list[str]":
    """Sanitize every plane of a descriptor, in place.

    Flattens any plane carrying a trapping CAML state op and strips the external
    ``<scriptObject>`` node from every plane (both trap ``WKPlatformPackageView``).
    Returns the ``main.caml`` paths that were rewritten (empty when the package is
    already safe). Called for already-modern descriptors too: a third-party
    package can publish its layers yet still carry a script/state op that crashes.
    """
    wallpaper_dir = _find_wallpaper_dir(descriptor_dir)
    if not wallpaper_dir:
        return []
    parsed = parse_logical_screen_class(
        _read_plist(os.path.join(wallpaper_dir, "Wallpaper.plist")).get(
            "logicalScreenClass"))
    width, height, _scale = parsed or (393, 852, 3)
    written = []
    for plane_dir in _plane_dirs(wallpaper_dir):
        role = plane_role(plane_dir)
        if not role:
            continue
        main_caml = os.path.join(plane_dir, "main.caml")
        if not os.path.isfile(main_caml):
            continue
        original_text = _read_text(main_caml)
        text = strip_scripts(original_text)
        if _has_unsupported_caml(text):
            _write_text(main_caml, _flatten_plane(role, plane_dir, width, height))
            written.append(main_caml)
        elif text != original_text:
            _write_text(main_caml, text)
            written.append(main_caml)
    return written


def _plane_dirs(wallpaper_dir: str) -> "list[str]":
    return [
        os.path.join(wallpaper_dir, name)
        for name in sorted(os.listdir(wallpaper_dir))
        if name.endswith(".ca") and os.path.isdir(os.path.join(wallpaper_dir, name))
    ]


def _read_plist(path: str) -> dict:
    try:
        with open(path, "rb") as handle:
            data = plistlib.load(handle)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _write_plist(path: str, data: dict) -> None:
    with open(path, "wb") as handle:
        plistlib.dump(data, handle, fmt=plistlib.FMT_BINARY)


def _wallpaper_bundles(contents_dir: str) -> "list[str]":
    """Wallpaper package folders inside one version ``contents`` folder."""
    try:
        names = sorted(os.listdir(contents_dir))
    except OSError:
        return []
    result = []
    for name in names:
        path = os.path.join(contents_dir, name)
        if not os.path.isdir(path):
            continue
        lower = name.lower()
        if lower.endswith(".wallpaper") or lower.endswith(".iphone"):
            result.append(path)
    return result


def _find_wallpaper_dir(descriptor_dir: str) -> "str | None":
    versions = os.path.join(descriptor_dir, "versions")
    if not os.path.isdir(versions):
        return None
    for version in sorted(os.listdir(versions)):
        contents = os.path.join(versions, version, "contents")
        if not os.path.isdir(contents):
            continue
        bundles = _wallpaper_bundles(contents)
        if bundles:
            return bundles[0]
    return None


def _is_clownfish_bundle(path: str) -> bool:
    name = os.path.basename(path).lower()
    return name.endswith(".wallpaper") and ".clownfish-" in name


def _logical_screen_class(data: dict, screen=None) -> str:
    value = str(data.get("logicalScreenClass") or "").strip()
    if value:
        return value
    if screen:
        width, height, scale = screen
        return f"{width}w-{height}h@{scale}x~iphone"
    return DEFAULT_SCREEN_CLASS


def _asset_id(data: dict) -> str:
    assets = (data.get("assets") or {}).get("lockAndHome") or {}
    if isinstance(assets, dict):
        variant = assets.get("default") or (
            next(iter(assets.values())) if assets else {})
        if isinstance(variant, dict) and variant.get("identifier") is not None:
            return str(variant["identifier"])
    if data.get("identifier") is not None:
        return str(data["identifier"])
    return DEFAULT_ASSET_ID


def _clownfish_bundle_name(wallpaper_dir: str, screen=None) -> str:
    data = _read_plist(os.path.join(wallpaper_dir, "Wallpaper.plist"))
    screen_class = _logical_screen_class(data, screen)
    return f"{_asset_id(data)}.{CLOWNFISH_FAMILY}-{screen_class}.wallpaper"


def _screen_label(wallpaper_dir: str, screen=None) -> str:
    data = _read_plist(os.path.join(wallpaper_dir, "Wallpaper.plist"))
    parsed = parse_logical_screen_class(data.get("logicalScreenClass"))
    if parsed is None:
        parsed = screen or DEFAULT_SCREEN
    width, height, scale = parsed
    return f"{width}x{height}@{scale}x"


def wallpaper_family(descriptor_dir: str) -> "str | None":
    """The ``Wallpaper.plist`` ``family`` (e.g. ``Clownfish``/``Marble``), if any."""
    wallpaper_dir = _find_wallpaper_dir(descriptor_dir)
    if not wallpaper_dir:
        return None
    data = _read_plist(os.path.join(wallpaper_dir, "Wallpaper.plist"))
    family = data.get("family")
    return str(family) if family is not None else None


def is_mercury(descriptor_dir: str) -> bool:
    """True for a Mercury (spatial photo) package, detected by provider path or family."""
    normalized = descriptor_dir.replace(os.sep, "/")
    if MERCURY_PROVIDER in normalized:
        return True
    family = wallpaper_family(descriptor_dir)
    return family is not None and family.lower() == MERCURY_FAMILY.lower()


def is_legacy_descriptor(descriptor_dir: str) -> bool:
    """True while the descriptor's wallpaper folder is not named Clownfish."""
    wallpaper_dir = _find_wallpaper_dir(descriptor_dir)
    if not wallpaper_dir:
        return False
    return not _is_clownfish_bundle(wallpaper_dir)


def legacy_families(tendie_path: str) -> "list[str]":
    """Families of the non-Clownfish wallpapers inside a ``.tendies`` archive.

    Read straight out of the zip so the import prompt can be raised before the
    tendie is ever staged for a restore.
    """
    families = []
    seen = set()
    with zipfile.ZipFile(tendie_path) as archive:
        bundles: dict[str, bytes | None] = {}
        for name in archive.namelist():
            normalized = name.replace("\\", "/")
            lowered = normalized.lower()
            if "__macosx/" in lowered or os.path.basename(normalized).startswith("._"):
                continue
            parts = normalized.split("/")
            cut = next((index for index, part in enumerate(parts)
                        if part.lower().endswith((".wallpaper", ".iphone"))), None)
            if cut is None:
                continue
            bundle = "/".join(parts[:cut + 1])
            if bundle not in bundles:
                bundles[bundle] = None
            if "/".join(parts[cut + 1:]) == "Wallpaper.plist":
                bundles[bundle] = archive.read(name)
        for bundle, raw_plist in sorted(bundles.items()):
            base = bundle.rsplit("/", 1)[-1]
            if ".clownfish-" in base.lower():
                continue
            family = ""
            if raw_plist:
                try:
                    family = str(plistlib.loads(raw_plist).get("family") or "")
                except Exception:
                    family = ""
            if family.lower() == MERCURY_FAMILY.lower():
                continue
            label = family or base
            if label not in seen:
                seen.add(label)
                families.append(label)
    return families


def conversion_action(descriptor_dir: str,
                      repack_families: "frozenset[str] | set[str]" = REPACK_FAMILIES
                      ) -> str:
    """Decide whether a descriptor should be repacked to Clownfish.

    Mercury is skipped outright, an already-Clownfish package is kept as-is,
    and only the legacy families in ``repack_families`` are repacked.
    """
    if is_mercury(descriptor_dir):
        return ACTION_SKIP
    if not is_legacy_descriptor(descriptor_dir):
        return ACTION_KEEP
    family = wallpaper_family(descriptor_dir)
    if family is not None and family in repack_families:
        return ACTION_REPACK
    return ACTION_KEEP


def _update_userinfo(contents_dir: str, bundle_name: str) -> "str | None":
    path = os.path.join(contents_dir, "com.apple.posterkit.provider.contents.userInfo")
    if not os.path.isfile(path):
        return None
    data = _read_plist(path)
    if not data:
        return None
    if data.get("wallpaperRepresentingFileName") == bundle_name:
        return None
    data["wallpaperRepresentingFileName"] = bundle_name
    _write_plist(path, data)
    return path


def iter_descriptor_dirs(root: str):
    """Yield every folder under ``root`` that looks like a wallpaper descriptor.

    ``__MACOSX`` resource-fork trees (macOS-created ``.tendies``) mirror every
    real descriptor but hold AppleDouble stubs, so they are pruned.
    """
    for dirpath, dirnames, _filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d.lower() != "__macosx"]
        if os.path.basename(dirpath) == "versions" and os.path.isdir(dirpath):
            descriptor_dir = os.path.dirname(dirpath)
            if _find_wallpaper_dir(descriptor_dir):
                yield descriptor_dir
            dirnames[:] = []


def convert_descriptor(descriptor_dir: str,
                       screen: "tuple[int, int, int] | None" = None,
                       max_multiplier: float = DEFAULT_MAX_ADAPTIVE_TIME_MULTIPLIER,
                       ) -> dict:
    """Rename one descriptor's wallpaper folder to the Clownfish name in place."""
    versions = os.path.join(descriptor_dir, "versions")
    if not os.path.isdir(versions):
        raise ConversionError(f"{descriptor_dir} has no versions folder")

    converted = None
    changed_files = []
    for version in sorted(os.listdir(versions)):
        contents = os.path.join(versions, version, "contents")
        if not os.path.isdir(contents):
            continue
        bundles = _wallpaper_bundles(contents)
        if not bundles:
            continue
        chosen = next((bundle for bundle in bundles
                       if _is_clownfish_bundle(bundle)), None)
        if chosen is None:
            source = bundles[0]
            target_name = _clownfish_bundle_name(source, screen)
            target = os.path.join(contents, target_name)
            if os.path.abspath(source) != os.path.abspath(target):
                if os.path.exists(target):
                    shutil.rmtree(target)
                os.rename(source, target)
            chosen = target
        userinfo = _update_userinfo(contents, os.path.basename(chosen))
        if userinfo:
            changed_files.append(userinfo)
        for dirpath, _dirs, names in os.walk(chosen):
            for name in sorted(names):
                changed_files.append(os.path.join(dirpath, name))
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


def convert_tree(root: str, screen: "tuple[int, int, int] | None" = None,
                 max_multiplier: float = DEFAULT_MAX_ADAPTIVE_TIME_MULTIPLIER,
                 dry_run: bool = False) -> "list[dict]":
    """Convert every legacy descriptor under ``root`` (extracted tendie tree)."""
    results = []
    for descriptor_dir in iter_descriptor_dirs(root):
        if is_mercury(descriptor_dir) or not is_legacy_descriptor(descriptor_dir):
            continue
        wallpaper_dir = _find_wallpaper_dir(descriptor_dir)
        if dry_run:
            results.append({
                "descriptor": descriptor_dir,
                "wallpaper": _clownfish_bundle_name(wallpaper_dir, screen),
                "screen": _screen_label(wallpaper_dir, screen),
                "planes": [plane_role(p) for p in _plane_dirs(wallpaper_dir)],
                "dry_run": True,
            })
            continue
        results.append(convert_descriptor(descriptor_dir, screen, max_multiplier))
    return results


def rename_descriptors_to_skeleton(root: str) -> "list[dict]":
    """Normalize every Clownfish descriptor under ``root`` to the stock name."""
    results = []
    for descriptor_dir in iter_descriptor_dirs(root):
        wallpaper_dir = _find_wallpaper_dir(descriptor_dir)
        if not wallpaper_dir:
            continue
        family = wallpaper_family(descriptor_dir)
        if not _is_clownfish_bundle(wallpaper_dir) and (
                not family or family.lower() != CLOWNFISH_FAMILY.lower()):
            continue
        summary = convert_descriptor(descriptor_dir)
        results.append({
            "descriptor": descriptor_dir,
            "wallpaper": summary["wallpaper"],
            "planes": summary["planes"],
        })
    return results


def _parse_screen_arg(value: str) -> "tuple[int, int, int]":
    parsed = parse_logical_screen_class(value)
    if not parsed:
        raise ValueError(f"expected WxH@S (e.g. 393x852@3), got {value!r}")
    return parsed


def main(argv: "list[str] | None" = None) -> int:
    """CLI: convert a ``.tendies`` / extracted tree to the Clownfish layout."""
    import argparse
    import shutil
    import tempfile

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("input", help=".tendies file or extracted directory")
    parser.add_argument("--out", help="output .tendies or directory (default: <input>.converted.tendies)")
    parser.add_argument("--screen", help="override target screen, e.g. 393x852@3")
    parser.add_argument("--max-multiplier", type=float,
                        default=DEFAULT_MAX_ADAPTIVE_TIME_MULTIPLIER)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)

    screen = _parse_screen_arg(args.screen) if args.screen else None
    is_zip = os.path.isfile(args.input) and zipfile.is_zipfile(args.input)
    work = tempfile.mkdtemp(prefix="gn_convert_")
    source_dir = work
    try:
        if is_zip:
            with zipfile.ZipFile(args.input) as archive:
                from src.controllers.archive_safety import checked_members
                checked_members(archive)
                archive.extractall(work)
        else:
            source_dir = args.input

        results = convert_tree(source_dir, screen, args.max_multiplier, args.dry_run)
        for item in results:
            print(f"{'[dry] ' if args.dry_run else ''}{item['wallpaper']} "
                  f"-> {item.get('screen', '?')} planes={item.get('planes')}")
        if not results:
            print("No legacy wallpaper found (nothing to do).")
            return 0

        if args.dry_run:
            return 0

        out = args.out
        if not out:
            if is_zip:
                base = os.path.splitext(args.input)[0]
                out = base + ".converted.tendies"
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
