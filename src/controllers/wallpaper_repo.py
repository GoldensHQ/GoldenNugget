"""Custom wallpaper repositories (Wallpaper Sources).

A source is either a local folder or an HTTP(S) repository (a GitHub repo URL,
a raw base URL, or a direct URL to the manifest). Layout::

    gnwallpaperrepo.yaml                 repository metadata
    content/wp/<name>.tendies            wallpapers
    content/wp/<name>.gnuggetmetadata    author / wallpaper name (sidecar)
    content/passcode/<name>.passthm      passcode keypad themes
    contents/preview/wp/<name>.<img>     wallpaper previews
    contents/preview/passcode/<name>.<img>  passcode theme previews

``gnwallpaperrepo.yaml``::

    name: My Wallpapers
    author: Someone
    description: My collection
    version: 1.0.0
    wallpapers:
      - file: content/wp/my_wallpaper.tendies
        preview: contents/preview/wp/my_wallpaper.gif
    passcode:
      - file: content/passcode/my_theme.passthm
        preview: contents/preview/passcode/my_theme.png
        name: My Theme
        author: Someone

Each wallpaper may also carry its metadata in a companion
``.gnuggetmetadata`` file (YAML or JSON) with ``name`` and ``author``::

    name: My Wallpaper
    author: Someone

The sidecar may be ``<file>.gnuggetmetadata``, ``<stem>.gnuggetmetadata``, a
single ``.gnuggetmetadata`` mapping file names to metadata in the same folder,
or embedded inside the ``.tendies`` zip. For local folders the item lists may
be omitted: ``content/wp``, ``content/passcode`` and the preview folders are
scanned directly.

This module is Qt-free; the GUI downloaders do the network I/O.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import urllib.parse
import urllib.request
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from src.utils.paths import app_data_dir

MANIFEST_NAME = "gnwallpaperrepo.yaml"
METADATA_NAME = ".gnuggetmetadata"
WALLPAPER_EXTS = (".tendies",)
PASSCODE_EXTS = (".passthm",)
PREVIEW_EXTS = (".gif", ".png", ".jpg", ".jpeg", ".webp")

WALLPAPER_DIR = "content/wp"
PASSCODE_DIR = "content/passcode"
PREVIEW_DIRS = {
    "wp": ("contents/preview/wp", "content/preview/wp"),
    "passcode": ("contents/preview/passcode", "content/preview/passcode"),
}
SCAN_DIRS = {
    "wp": ("content/wp", "contents/wp"),
    "passcode": ("content/passcode", "contents/passcode"),
}

_SOURCES_FILE = "wallpaper_sources.json"

#: Source always present in the picker, even before the user adds anything.
DEFAULT_REPO_URL = "https://github.com/GoldensHQ/wallpaper-repo"
DEFAULT_REPO_NAME = "GoldensHQ Wallpapers"
DEFAULT_SOURCES = [
    {"url": DEFAULT_REPO_URL, "name": DEFAULT_REPO_NAME, "default": True},
]

_Loader = getattr(yaml, "CSafeLoader", yaml.SafeLoader)


class RepoError(ValueError):
    """A source reference or repository manifest is not valid."""


@dataclass
class RepoEntry:
    """One wallpaper or passcode theme declared by a repository."""

    file: str
    preview: str = ""
    metadata: str = ""
    name: str = ""
    author: str = ""


@dataclass
class RepoManifest:
    name: str = ""
    author: str = ""
    description: str = ""
    version: str = ""
    wallpapers: list[RepoEntry] = field(default_factory=list)
    passcodes: list[RepoEntry] = field(default_factory=list)


@dataclass
class RepoRef:
    """Resolved location of a source: local folder or remote base URL."""

    kind: str  # "local" or "remote"
    base: str
    manifest_url: str


# --------------------------------------------------------------------------- #
# Source references
# --------------------------------------------------------------------------- #

def _clean_rel(value) -> str:
    text = str(value or "").strip().replace("\\", "/")
    while text.startswith("./"):
        text = text[2:]
    text = text.lstrip("/")
    parts = [part for part in text.split("/") if part not in ("", ".")]
    if any(part == ".." for part in parts):
        return ""
    return "/".join(parts)


def _github_ref(text: str):
    url = urllib.parse.urlsplit(text)
    host = url.netloc.lower()
    parts = [part for part in url.path.split("/") if part]
    if host in ("github.com", "www.github.com"):
        if len(parts) < 2:
            raise RepoError("GitHub address must include the owner and repository.")
        owner, repo = parts[0], parts[1]
        if repo.endswith(".git"):
            repo = repo[:-4]
        branch = "main"
        if len(parts) >= 4 and parts[2] == "tree":
            branch = parts[3]
        elif len(parts) > 2 and parts[2] != "tree":
            raise RepoError("Unsupported GitHub address. Use the repository URL.")
        base = f"https://raw.githubusercontent.com/{owner}/{repo}/{branch}/"
        return RepoRef("remote", base, base + MANIFEST_NAME)
    if host == "raw.githubusercontent.com":
        if len(parts) < 3:
            raise RepoError("GitHub raw address must include owner, repository and branch.")
        owner, repo, branch = parts[0], parts[1], parts[2]
        rest = parts[3:]
        if rest and rest[-1] in ("gnwallpaperrepo.yaml", "gnwallpaperrepo.yml"):
            base = f"https://raw.githubusercontent.com/{owner}/{repo}/{branch}/"
            return RepoRef("remote", base, base + MANIFEST_NAME)
        base_path = "/".join(rest)
        if base_path and not base_path.endswith("/"):
            base_path = base_path.rsplit("/", 1)[0] + "/" if "/" in base_path else ""
        base = f"https://raw.githubusercontent.com/{owner}/{repo}/{branch}/" + base_path
        return RepoRef("remote", base, base + MANIFEST_NAME)
    return None


def resolve_ref(text: str) -> RepoRef:
    """Resolve user input (folder, GitHub URL, base URL or manifest URL)."""
    raw = str(text or "").strip()
    if not raw:
        raise RepoError("Enter a repository address or folder.")
    if raw.startswith("~"):
        raw = os.path.expanduser(raw)
    if raw.lower().startswith("file:"):
        parsed = urllib.parse.urlsplit(raw)
        raw = urllib.request.url2pathname(parsed.path)
        if re.match(r"^/[A-Za-z]:", raw):
            raw = raw[1:]
    if re.match(r"^[A-Za-z]:[\\/]", raw) or raw.startswith(("/", "\\\\")) or os.path.isdir(raw):
        path = os.path.abspath(os.path.expanduser(raw))
        if not os.path.isdir(path):
            raise RepoError("Folder not found.")
        return RepoRef("local", path, os.path.join(path, MANIFEST_NAME))
    lowered = raw.lower()
    if lowered.startswith("http://") or lowered.startswith("https://"):
        github = _github_ref(raw)
        if github is not None:
            return github
        parsed = urllib.parse.urlsplit(raw)
        if not parsed.netloc:
            raise RepoError("Invalid repository address.")
        path = parsed.path or "/"
        if path.lower().endswith((".yaml", ".yml")):
            base = parsed._replace(path=path.rsplit("/", 1)[0] + "/", query="", fragment="").geturl()
            return RepoRef("remote", base, raw)
        if not path.endswith("/"):
            path += "/"
        base = parsed._replace(path=path, query="", fragment="").geturl()
        return RepoRef("remote", base, base + MANIFEST_NAME)
    raise RepoError("Use a folder path or an http(s) repository address.")


def join_ref(ref: RepoRef, rel: str) -> str:
    """Turn a relative repo path into a local path or a remote URL."""
    clean = _clean_rel(rel)
    if not clean:
        return ""
    if ref.kind == "local":
        return os.path.join(ref.base, *clean.split("/"))
    return ref.base + urllib.parse.quote(clean, safe="/")


# --------------------------------------------------------------------------- #
# Manifest + entries parsing
# --------------------------------------------------------------------------- #

def _entry_from_raw(raw, *, default_ext: str = "") -> RepoEntry | None:
    if isinstance(raw, str):
        raw = {"file": raw}
    if not isinstance(raw, dict):
        return None
    file_rel = _clean_rel(raw.get("file") or raw.get("path") or raw.get("url"))
    if not file_rel:
        return None
    if default_ext and not file_rel.lower().endswith(default_ext):
        file_rel += default_ext
    author = raw.get("author") or raw.get("authors") or raw.get("creator") or ""
    if isinstance(author, list):
        author = ", ".join(str(item) for item in author)
    return RepoEntry(
        file=file_rel,
        preview=_clean_rel(raw.get("preview") or raw.get("preview_file")),
        metadata=_clean_rel(raw.get("metadata") or raw.get("metadata_file")),
        name=str(raw.get("name") or raw.get("title") or "").strip(),
        author=str(author).strip(),
    )


def _parse_entries(items) -> list[RepoEntry]:
    if not isinstance(items, list):
        return []
    entries = []
    for raw in items:
        entry = _entry_from_raw(raw)
        if entry is not None:
            entries.append(entry)
    return entries


def parse_manifest(text: str) -> RepoManifest:
    """Parse ``gnwallpaperrepo.yaml`` text into a :class:`RepoManifest`."""
    try:
        data = yaml.load(text, Loader=_Loader)
    except yaml.YAMLError as error:
        raise RepoError(f"Invalid {MANIFEST_NAME}: {error}") from error
    if data is None:
        data = {}
    if not isinstance(data, dict):
        raise RepoError(f"{MANIFEST_NAME} must be a YAML mapping.")
    author = data.get("author") or data.get("authors") or ""
    if isinstance(author, list):
        author = ", ".join(str(item) for item in author)
    wallpapers = _parse_entries(data.get("wallpapers") or data.get("wp") or [])
    passcodes = _parse_entries(
        data.get("passcode")
        or data.get("passcodes")
        or data.get("passcode_themes")
        or data.get("passthemes")
        or []
    )
    return RepoManifest(
        name=str(data.get("name") or data.get("title") or "").strip(),
        author=str(author).strip(),
        description=str(data.get("description") or "").strip(),
        version=str(data.get("version") or "").strip(),
        wallpapers=wallpapers,
        passcodes=passcodes,
    )


def metadata_sidecar_candidates(entry: RepoEntry) -> list[str]:
    """Relative paths where an entry's ``.gnuggetmetadata`` sidecar may live."""
    candidates = []
    if entry.metadata:
        candidates.append(entry.metadata)
    then = entry.file
    candidates.append(then + METADATA_NAME)
    stem = then.rsplit(".", 1)[0] if "." in then.rsplit("/", 1)[-1] else then
    candidates.append(stem + METADATA_NAME)
    folder = then.rsplit("/", 1)[0] if "/" in then else ""
    candidates.append((folder + "/" if folder else "") + METADATA_NAME)
    seen = set()
    result = []
    for candidate in candidates:
        if candidate and candidate not in seen:
            seen.add(candidate)
            result.append(candidate)
    return result


def _metadata_entry_matches(key: str, file_rel: str) -> bool:
    clean = _clean_rel(key)
    if not clean:
        return False
    base = file_rel.rsplit("/", 1)[-1]
    stem = base.rsplit(".", 1)[0] if "." in base else base
    return clean in (file_rel, base, stem) or clean.casefold() in (
        file_rel.casefold(), base.casefold(), stem.casefold())


def _text_value(value) -> str:
    if value is None:
        return ""
    if isinstance(value, list):
        return ", ".join(str(item) for item in value)
    return str(value).strip()


def _single_metadata(data) -> tuple[str, str]:
    author = data.get("author") or data.get("authors") or data.get("creator") or ""
    return _text_value(data.get("name") or data.get("title")), _text_value(author)


def parse_metadata_text(text: str, file_rel: str) -> tuple[str, str]:
    """Read ``name`` and ``author`` from a ``.gnuggetmetadata`` payload."""
    try:
        data = yaml.load(text, Loader=_Loader)
    except yaml.YAMLError:
        return "", ""
    if isinstance(data, list):
        for item in data:
            if not isinstance(item, dict):
                continue
            key = item.get("file") or item.get("path") or item.get("filename")
            if key and _metadata_entry_matches(str(key), file_rel):
                return _single_metadata(item)
        for item in data:
            if isinstance(item, dict) and (item.get("name") or item.get("author")):
                return _single_metadata(item)
        return "", ""
    if not isinstance(data, dict):
        return "", ""
    if data.get("name") or data.get("title") or data.get("author") or data.get("authors"):
        return _single_metadata(data)
    # Mapping file name -> metadata dict.
    for key, value in data.items():
        if isinstance(value, dict) and _metadata_entry_matches(str(key), file_rel):
            return _single_metadata(value)
    # {"wallpapers": [...]} form.
    nested = data.get("wallpapers") or data.get("items")
    if isinstance(nested, list):
        for item in nested:
            if not isinstance(item, dict):
                continue
            key = item.get("file") or item.get("path") or item.get("filename")
            if key and _metadata_entry_matches(str(key), file_rel):
                return _single_metadata(item)
    return "", ""


def read_local_metadata(ref: RepoRef, entry: RepoEntry) -> tuple[str, str]:
    """Read sidecar metadata for a local wallpaper entry."""
    for rel in metadata_sidecar_candidates(entry):
        path = os.path.join(ref.base, *rel.split("/"))
        try:
            with open(path, "r", encoding="utf-8") as handle:
                name, author = parse_metadata_text(handle.read(), entry.file)
            if name or author:
                return name, author
        except OSError:
            continue
    # One .gnuggetmetadata file for the whole folder.
    folder_rel = entry.file.rsplit("/", 1)[0] if "/" in entry.file else ""
    mapping_rel = (folder_rel + "/" if folder_rel else "") + METADATA_NAME
    mapping_path = os.path.join(ref.base, *mapping_rel.split("/"))
    try:
        with open(mapping_path, "r", encoding="utf-8") as handle:
            name, author = parse_metadata_text(handle.read(), entry.file)
        if name or author:
            return name, author
    except OSError:
        pass
    # Metadata carried inside the .tendies zip itself.
    path = os.path.join(ref.base, *entry.file.split("/"))
    try:
        with zipfile.ZipFile(path, "r") as archive:
            for member in archive.namelist():
                if member.rsplit("/", 1)[-1] == METADATA_NAME:
                    text = archive.read(member).decode("utf-8", "replace")
                    name, author = parse_metadata_text(text, entry.file)
                    if name or author:
                        return name, author
    except (OSError, zipfile.BadZipFile):
        pass
    return "", ""


def _stem(file_rel: str) -> str:
    base = file_rel.rsplit("/", 1)[-1]
    return base.rsplit(".", 1)[0] if "." in base else base


def _find_local_preview(ref: RepoRef, section: str, stem: str) -> str:
    wanted = stem.casefold()
    for preview_dir in PREVIEW_DIRS[section]:
        folder = os.path.join(ref.base, *preview_dir.split("/"))
        try:
            names = os.listdir(folder)
        except OSError:
            continue
        for candidate in sorted(names):
            lower = candidate.lower()
            if not lower.endswith(PREVIEW_EXTS):
                continue
            if candidate.rsplit(".", 1)[0].casefold() == wanted:
                return f"{preview_dir}/{candidate}"
    return ""


def _scan_local_entries(ref: RepoRef, section: str, exts: tuple[str, ...]) -> list[RepoEntry]:
    entries = []
    seen = set()
    for scan_dir in SCAN_DIRS[section]:
        folder = os.path.join(ref.base, *scan_dir.split("/"))
        try:
            names = sorted(os.listdir(folder))
        except OSError:
            continue
        for name in names:
            if not name.lower().endswith(exts):
                continue
            rel = f"{scan_dir}/{name}"
            if rel in seen:
                continue
            seen.add(rel)
            entries.append(RepoEntry(
                file=rel,
                preview=_find_local_preview(ref, section, _stem(rel)),
            ))
    return entries


def default_preview_rel(section: str, file_rel: str) -> str:
    preview_dir = PREVIEW_DIRS[section][0]
    return f"{preview_dir}/{_stem(file_rel)}.gif"


def complete_local_manifest(manifest: RepoManifest, ref: RepoRef) -> RepoManifest:
    """Fill missing entries/previews from a local folder layout."""
    if not manifest.wallpapers:
        manifest.wallpapers = _scan_local_entries(ref, "wp", WALLPAPER_EXTS)
    if not manifest.passcodes:
        manifest.passcodes = _scan_local_entries(ref, "passcode", PASSCODE_EXTS)
    for entry in manifest.wallpapers:
        if not entry.preview:
            entry.preview = _find_local_preview(ref, "wp", _stem(entry.file))
    for entry in manifest.passcodes:
        if not entry.preview:
            entry.preview = _find_local_preview(ref, "passcode", _stem(entry.file))
    if not manifest.name:
        manifest.name = os.path.basename(ref.base.rstrip("\\/")) or "Local source"
    return manifest


def read_local_repo(ref: RepoRef) -> RepoManifest:
    """Load and complete the manifest of a local repository folder."""
    manifest = RepoManifest()
    try:
        with open(ref.manifest_url, "r", encoding="utf-8") as handle:
            manifest = parse_manifest(handle.read())
    except OSError:
        pass
    except RepoError:
        raise
    return complete_local_manifest(manifest, ref)


def parse_remote_manifest(data: bytes, ref: RepoRef) -> RepoManifest:
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as error:
        raise RepoError(f"{MANIFEST_NAME} is not UTF-8 text.") from error
    manifest = parse_manifest(text)
    for entry in manifest.wallpapers:
        if not entry.preview:
            entry.preview = default_preview_rel("wp", entry.file)
    for entry in manifest.passcodes:
        if not entry.preview:
            entry.preview = default_preview_rel("passcode", entry.file)
    if not manifest.name:
        manifest.name = urllib.parse.urlsplit(ref.base).netloc or "Remote source"
    return manifest


# --------------------------------------------------------------------------- #
# Custom source registry
# --------------------------------------------------------------------------- #

def sources_store_path() -> Path:
    return app_data_dir() / _SOURCES_FILE


def load_custom_sources() -> list[dict]:
    """Default + stored custom sources: ``[{"url", "name", "default"}, ...]``."""
    listed = []
    path = sources_store_path()
    try:
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError):
        data = []
    if isinstance(data, list):
        for item in data:
            url = ""
            name = ""
            if isinstance(item, str):
                url = item.strip()
            elif isinstance(item, dict):
                url = str(item.get("url") or "").strip()
                name = str(item.get("name") or "").strip()
            if url:
                listed.append({"url": url, "name": name})
    sources = []
    seen = set()
    for default in DEFAULT_SOURCES:
        url = default["url"]
        seen.add(url.casefold())
        name = default["name"]
        for item in listed:
            if item["url"].casefold() == url.casefold() and item.get("name"):
                name = item["name"]
                break
        sources.append({"url": url, "name": name, "default": True})
    for item in listed:
        if item["url"].casefold() in seen:
            continue
        seen.add(item["url"].casefold())
        sources.append({"url": item["url"], "name": item.get("name", "")})
    return sources


def save_custom_sources(sources: list[dict]) -> None:
    """Persist user-added sources; default sources are never written."""
    default_urls = {item["url"].casefold() for item in DEFAULT_SOURCES}
    path = sources_store_path()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(
                [
                    {"url": item.get("url", ""), "name": item.get("name", "")}
                    for item in sources
                    if str(item.get("url", "")).casefold() not in default_urls
                ],
                handle, ensure_ascii=False, indent=2)
    except OSError:
        pass


def custom_source_id(url: str) -> str:
    return "custom_" + hashlib.md5(url.strip().encode("utf-8")).hexdigest()[:10]


def source_label(source: dict) -> str:
    return source.get("name") or source.get("url") or "Custom source"


def add_custom_source(text: str, name: str = "") -> list[dict]:
    """Validate and save a new source; returns the updated source list."""
    ref = resolve_ref(text)
    raw = str(text or "").strip()
    sources = load_custom_sources()
    for existing in sources:
        if existing["url"].casefold() == raw.casefold():
            raise RepoError("This source is already added.")
        try:
            other = resolve_ref(existing["url"])
        except RepoError:
            continue
        if other.kind == ref.kind and other.base == ref.base:
            raise RepoError("This source is already added.")
    sources.append({"url": raw, "name": name})
    save_custom_sources(sources)
    return load_custom_sources()


def remove_custom_source(url: str) -> list[dict]:
    if any(item["url"].casefold() == url.strip().casefold()
           for item in DEFAULT_SOURCES):
        return load_custom_sources()
    sources = [source for source in load_custom_sources()
               if source["url"] != url and not source.get("default")]
    save_custom_sources(sources)
    return load_custom_sources()


def set_custom_source_name(url: str, name: str) -> list[dict]:
    if any(item["url"].casefold() == url.strip().casefold()
           for item in DEFAULT_SOURCES):
        return load_custom_sources()
    sources = [source for source in load_custom_sources()
               if not source.get("default")]
    changed = False
    for source in sources:
        if source["url"] == url and name and source.get("name") != name:
            source["name"] = name
            changed = True
    if changed:
        save_custom_sources(sources)
    return load_custom_sources()
