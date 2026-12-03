"""Offline tests for the temporary idevicebackup2 Phase 3 path.

Run: python -m unittest tools.test_restore_idevicebackup2
"""
import os
import stat
import sys
import tempfile
import unittest
from unittest.mock import patch

from src.exceptions.nugget_exception import NuggetException
from src.restore import restore

_SCRIPT = """#!/bin/sh
printf '%s\\n' "$@" > "{args_file}"
printf 'BACKUP_PASSWORD=%s\\n' "$BACKUP_PASSWORD" > "{env_file}"
printf 'Backup     [####......................]  42%%\\n'
printf 'Backup     [##########################]  100%%\\n'
printf 'Restore Successful.\\n'
exit {code}
"""


class Idevicebackup2Tests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.addCleanup(self.tempdir.cleanup)
        self.args_file = os.path.join(self.tempdir.name, "args")
        self.env_file = os.path.join(self.tempdir.name, "env")
        self.binary = os.path.join(self.tempdir.name, "idevicebackup2")
        self.addCleanup(os.environ.pop,
                        "GOLDENNUGGET_IDEVICEBACKUP2_PATH", None)

    def _fake_tool(self, code=0):
        with open(self.binary, "w") as handle:
            handle.write(_SCRIPT.format(args_file=self.args_file,
                                        env_file=self.env_file, code=code))
        os.chmod(self.binary, os.stat(self.binary).st_mode | stat.S_IXUSR)

    def _read(self, path):
        with open(path) as handle:
            return handle.read()

    async def test_restore_flags_progress_and_password(self):
        self._fake_tool()
        progress = []
        with patch.dict(os.environ,
                        {"GOLDENNUGGET_IDEVICEBACKUP2_PATH": self.binary}):
            await restore._restore_with_idevicebackup2(
                "/tmp/backups", "00008120-0006155436F0E01E",
                progress_callback=progress.append,
                backup_password="hunter2")

        args = self._read(self.args_file).split()
        self.assertEqual(args[:4], ["-u", "00008120-0006155436F0E01E",
                                    "-s", "00008120-0006155436F0E01E"])
        self.assertIn("--system", args)
        self.assertIn("--no-reboot", args)
        self.assertIn("--copy", args)
        self.assertIn("--skip-apps", args)
        self.assertEqual(args[-2:], ["restore", "/tmp/backups"])
        # The password rides the environment, never argv.
        self.assertNotIn("hunter2", args)
        self.assertEqual(self._read(self.env_file).strip(),
                         "BACKUP_PASSWORD=hunter2")
        self.assertEqual(progress, [42.0, 100.0])

    async def test_reboot_variant_omits_no_reboot(self):
        self._fake_tool()
        with patch.dict(os.environ,
                        {"GOLDENNUGGET_IDEVICEBACKUP2_PATH": self.binary}):
            await restore._restore_with_idevicebackup2(
                "/tmp/backups", "UDID", progress_callback=lambda value: None,
                reboot=True)
        args = self._read(self.args_file).split()
        self.assertNotIn("--no-reboot", args)

    async def test_nonzero_exit_raises_with_tool_output(self):
        self._fake_tool(code=1)
        with patch.dict(os.environ,
                        {"GOLDENNUGGET_IDEVICEBACKUP2_PATH": self.binary}):
            with self.assertRaises(NuggetException) as caught:
                await restore._restore_with_idevicebackup2(
                    "/tmp/backups", "UDID",
                    progress_callback=lambda value: None)
        self.assertIn("exit code 1", str(caught.exception))
        self.assertIn("Restore Successful.", caught.exception.detailed_text)

    async def test_missing_binary_is_an_explicit_error(self):
        with patch.dict(os.environ,
                        {"GOLDENNUGGET_IDEVICEBACKUP2_PATH":
                         os.path.join(self.tempdir.name, "nope")}):
            with self.assertRaises(NuggetException) as caught:
                await restore._restore_with_idevicebackup2(
                    "/tmp/backups", "UDID",
                    progress_callback=lambda value: None)
        self.assertIn("was not found", str(caught.exception))


class BackendSelectionTests(unittest.TestCase):
    """The Settings pref opts in; the environment flag still forces it."""

    def test_the_pref_enables_the_backend(self):
        with patch.dict(os.environ, {"GOLDENNUGGET_IDEVICEBACKUP2": ""}):
            self.assertTrue(restore.idevicebackup2_enabled(True))

    def test_the_environment_still_forces_the_backend(self):
        with patch.dict(os.environ, {"GOLDENNUGGET_IDEVICEBACKUP2": "1"}):
            self.assertTrue(restore.idevicebackup2_enabled(False))

    def test_off_when_neither_pref_nor_environment_asks_for_it(self):
        with patch.dict(os.environ, {"GOLDENNUGGET_IDEVICEBACKUP2": ""}):
            self.assertFalse(restore.idevicebackup2_enabled())

    def test_built_releases_default_to_the_backend(self):
        from src.devicemanagement import preference_manager
        with patch.object(sys, "frozen", True, create=True):
            self.assertTrue(preference_manager.default_idevicebackup2_backend())

    def test_source_runs_default_to_the_builtin_path(self):
        from src.devicemanagement import preference_manager
        self.assertFalse(preference_manager.default_idevicebackup2_backend())


class StaleRestoreApplicationsTests(unittest.IsolatedAsyncioTestCase):
    """A leftover RestoreApplications.plist makes iOS re-download apps."""

    def _fake_afc(self, exists=True, fail=False):
        class FakeAfc:
            removed = []
            def __init__(self, lockdown):
                self.lockdown = lockdown
            async def __aenter__(self):
                if fail:
                    raise OSError("afc unavailable")
                return self
            async def __aexit__(self, *exc_info):
                return False
            async def exists(self, path):
                return exists
            async def rm(self, path, force=False):
                FakeAfc.removed.append(path)
                return []
        FakeAfc.removed = []
        return FakeAfc

    async def test_stale_file_is_removed(self):
        fake = self._fake_afc(exists=True)
        with patch("pymobiledevice3.services.afc.AfcService", fake):
            await restore._clear_stale_restore_applications(object())
        self.assertEqual(fake.removed,
                         ["/iTunesRestore/RestoreApplications.plist"])

    async def test_absent_file_is_left_alone(self):
        fake = self._fake_afc(exists=False)
        with patch("pymobiledevice3.services.afc.AfcService", fake):
            await restore._clear_stale_restore_applications(object())
        self.assertEqual(fake.removed, [])

    async def test_afc_failure_never_aborts_the_restore(self):
        fake = self._fake_afc(fail=True)
        with patch("pymobiledevice3.services.afc.AfcService", fake):
            await restore._clear_stale_restore_applications(object())


class ExternalRebootWaitTests(unittest.IsolatedAsyncioTestCase):
    """Phase 5 must not push photos into the tool's still-pending reboot."""

    class _Device:
        def __init__(self, present):
            self.present = present
        def matches_udid(self, udid):
            return self.present

    async def _run(self, devices, grace):
        async def fake_list_devices(*args, **kwargs):
            return [self._Device(flag) for flag in devices]
        with patch("pymobiledevice3.usbmux.list_devices", fake_list_devices):
            return await restore._wait_for_external_reboot("UDID", grace=grace)

    async def test_detects_the_reboot_drop(self):
        self.assertTrue(await self._run([False], 5.0))

    async def test_reports_when_the_device_never_rebooted(self):
        self.assertFalse(await self._run([True], 0.2))


if __name__ == "__main__":
    unittest.main()
