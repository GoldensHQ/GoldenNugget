#!/usr/bin/env python3
"""Offline regressions for the CI-driven beta channel (``BETATYPE``).

compile.py bakes the channel into ``src._build_betatype`` because a frozen app
never sees the build runner's environment. These checks cover that path, the
runtime override and the user-facing version string without hardcoding the
current version or build number.

Run: python tools/test_version_betatype.py
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.beta_channel import bake_betatype  # noqa: E402
from src.version import (  # noqa: E402
    BETA_TYPES,
    App_Build,
    App_Version,
    normalize_betatype,
)

PROBE = """
import json
from src.version import BETATYPE, display_version
print(json.dumps({'channel': BETATYPE, 'display': display_version()}))
"""


class BetaTypeTest(unittest.TestCase):
    def probe(self, *, env_extra=None, cwd=ROOT, pythonpath=None):
        env = os.environ.copy()
        env.pop("BETATYPE", None)
        env.update(env_extra or {})
        if pythonpath is not None:
            env["PYTHONPATH"] = pythonpath
        else:
            env.pop("PYTHONPATH", None)
        return subprocess.run(
            [sys.executable, "-c", PROBE], cwd=cwd, env=env,
            capture_output=True, text=True, check=True,
        )

    def expected_display(self, channel):
        version = str(App_Version)
        build = int(App_Build)
        if build > 0:
            version += f" Beta {build}"
        if channel:
            version += f" ({channel})"
        return version

    def test_normalize_accepts_both_channels_and_an_empty_value(self):
        self.assertEqual(normalize_betatype(None), "")
        self.assertEqual(normalize_betatype("  "), "")
        for channel in BETA_TYPES:
            self.assertEqual(normalize_betatype(channel.lower()), channel)
            self.assertEqual(normalize_betatype(f" {channel.lower()} "), channel)

    def test_unknown_channel_is_rejected_at_import(self):
        with self.assertRaises(subprocess.CalledProcessError) as caught:
            self.probe(env_extra={"BETATYPE": "INTERNAL"})
        self.assertIn("BETATYPE must be", caught.exception.stderr)

    def test_environment_sets_channel_and_display(self):
        for channel in BETA_TYPES:
            result = json.loads(self.probe(env_extra={"BETATYPE": channel.lower()}).stdout)
            self.assertEqual(result["channel"], channel)
            self.assertEqual(result["display"], self.expected_display(channel))

    def test_missing_channel_keeps_a_beta_version_without_a_suffix(self):
        result = json.loads(self.probe(env_extra={"BETATYPE": ""}).stdout)
        self.assertEqual(result["channel"], "")
        self.assertEqual(result["display"], self.expected_display(""))

    def test_bake_writes_the_generated_module(self):
        channel = BETA_TYPES[1]
        with tempfile.TemporaryDirectory(prefix="gn_bake_") as tmp:
            destination = Path(tmp) / "_build_betatype.py"
            self.assertEqual(bake_betatype(destination, channel.lower()), channel)
            self.assertIn(
                f"BETATYPE = {channel!r}", destination.read_text(encoding="utf-8"))
            with self.assertRaises(ValueError):
                bake_betatype(destination, "INTERNAL")
            # A failed validation must not overwrite a good generated module.
            self.assertIn(
                f"BETATYPE = {channel!r}", destination.read_text(encoding="utf-8"))

    def test_baked_channel_survives_a_frozen_runtime(self):
        # Mimic compile.py's generated module in an isolated package: no
        # BETATYPE in the environment, exactly what a released app sees.
        with tempfile.TemporaryDirectory(prefix="gn_betatype_") as tmp:
            root = Path(tmp)
            package = root / "src"
            package.mkdir()
            (package / "__init__.py").write_text("", encoding="utf-8")
            for name in ("version.py", "beta_channel.py"):
                shutil.copy2(ROOT / "src" / name, package / name)
            baked = BETA_TYPES[0]
            (package / "_build_betatype.py").write_text(
                f"BETATYPE = {baked.lower()!r}\n", encoding="utf-8")
            result = json.loads(self.probe(cwd=root, pythonpath=str(root)).stdout)
        self.assertEqual(result["channel"], baked)
        self.assertEqual(result["display"], self.expected_display(baked))


if __name__ == "__main__":
    unittest.main(verbosity=2)
