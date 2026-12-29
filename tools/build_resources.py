"""Compile ``src/qt/resources.rcc`` with translations built from ``i18n/``.

``src/qt/translations/`` was removed so ``i18n/`` (the ``gNugget-i18n``
submodule) is the single source of truth for all translations.  Every
``i18n/Nugget_*.ts`` catalog is compiled into a temporary directory and
embedded into ``src/qt/resources.rcc`` under ``:/translations/translations/``.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from importlib.util import find_spec
from pathlib import Path


def _native_qt_tool_exists(*names: str) -> bool:
    """True when at least one native Qt tool binary ships inside PySide6.

    ``shutil.which("pyside6-rcc")`` finds the console wrapper even when the
    wheel ships no underlying Qt tool (e.g. the universal2 wheels used by the
    macOS workflow).  Probing the native paths first lets callers fall back
    cleanly without crashing mid-build.
    """
    spec = find_spec("PySide6")
    if spec is None or not spec.submodule_search_locations:
        return False
    root = Path(list(spec.submodule_search_locations)[0])
    for rel in (("Qt", "libexec"), ("Qt", "bin"), ()):
        for name in names:
            if (root.joinpath(*rel, name)).is_file():
                return True
    return False


def _find_tool(tool_name: str, native_names: tuple[str, ...]) -> str | None:
    """Locate a PySide6 CLI wrapper whose underlying Qt binary is present."""
    if not _native_qt_tool_exists(*native_names):
        return None
    found = shutil.which(tool_name)
    if found:
        return found
    suffix = ".exe" if os.name == "nt" else ""
    sibling = Path(sys.executable).resolve().parent / (tool_name + suffix)
    return str(sibling) if sibling.is_file() else None


def build_resources(repo_root: Path | None = None) -> bool:
    """Rebuild ``src/qt/resources.rcc`` from ``resources.qrc`` + ``i18n/``.

    Returns ``True`` when ``resources.rcc`` was regenerated successfully, or
    ``False`` when the Qt tools or required inputs are unavailable.
    """
    root = Path(repo_root).resolve() if repo_root else Path(__file__).resolve().parent.parent
    qt_dir = root / "src" / "qt"
    qrc_path = qt_dir / "resources.qrc"
    output_rcc = qt_dir / "resources.rcc"
    i18n_dir = root / "i18n"

    if not qrc_path.is_file():
        print(f"[!] Missing resource manifest: {qrc_path}")
        return False

    ts_files = sorted(i18n_dir.glob("Nugget_*.ts")) if i18n_dir.is_dir() else []
    if not ts_files:
        print(f"[!] No Nugget_*.ts translation files found in {i18n_dir}")
        return False

    rcc = _find_tool("pyside6-rcc", ("rcc.exe", "rcc"))
    lrelease = _find_tool("pyside6-lrelease", ("lrelease.exe", "lrelease"))
    if not rcc or not lrelease:
        return False

    with tempfile.TemporaryDirectory(prefix="gn_resources_") as tmp:
        tmp_dir = Path(tmp)
        qm_files: list[Path] = []
        for ts_path in ts_files:
            qm_path = tmp_dir / f"{ts_path.stem}.qm"
            result = subprocess.run(
                [lrelease, str(ts_path), "-qm", str(qm_path)],
                check=False,
            )
            if result.returncode != 0 or not qm_path.is_file():
                print(f"[!] pyside6-lrelease failed for {ts_path}")
                return False
            qm_files.append(qm_path)

        tree = ET.parse(qrc_path)
        rcc_root = tree.getroot()

        # Drop any legacy translation resource blocks if present and rewrite
        # static asset paths to absolute paths so rcc resolves them from tmp.
        for qres in list(rcc_root.findall("qresource")):
            prefix = qres.get("prefix", "")
            if prefix in ("/translations", "/ui_translations"):
                rcc_root.remove(qres)
                continue
            for file_el in qres.findall("file"):
                rel_path = (file_el.text or "").strip()
                if not rel_path:
                    continue
                if "alias" not in file_el.attrib:
                    file_el.set("alias", rel_path)
                file_el.text = (qt_dir / rel_path).resolve().as_posix()

        tr_block = ET.SubElement(rcc_root, "qresource", {"prefix": "/translations"})
        for qm_path in qm_files:
            file_el = ET.SubElement(
                tr_block, "file", {"alias": f"translations/{qm_path.name}"}
            )
            file_el.text = qm_path.resolve().as_posix()

        combined_qrc = tmp_dir / "resources_combined.qrc"
        ET.indent(rcc_root, space="    ", level=0)
        tree.write(combined_qrc, encoding="utf-8", xml_declaration=False)

        rcc_result = subprocess.run(
            [
                rcc,
                "--binary",
                "--compress-algo",
                "zlib",
                str(combined_qrc),
                "-o",
                str(output_rcc),
            ],
            check=False,
        )
        if rcc_result.returncode != 0:
            print("[!] pyside6-rcc failed to generate resources.rcc")
            return False

    print(f"[+] Built {output_rcc} with {len(qm_files)} translation catalog(s) from {i18n_dir}")
    return True


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    require = "--require" in args
    ok = build_resources()
    if not ok and require:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
