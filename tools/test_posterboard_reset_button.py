"""The PosterBoard page's "Reset PosterBoard" header action must actually run.

The header's right-hand actions are registered as *lazy* callables (the page
they belong to may still be a reserved, unbuilt stack slot). Every one of them
is connected to ``LiquidButton.clicked``, which invokes the callable — so the
callable has to CALL the page's method. A ``lambda: self.ios_posterboard
._reset_posterboard`` only *returned* the bound method: the click was swallowed
and the button did absolutely nothing (no dialog, no scheduled reset), which is
exactly how the field bug read.

Covers both halves of that complaint:

* the click invokes the page method (the wiring), for every header action;
* accepting the dialog schedules the reset on the tweak state, so the next
  apply executes it (the payload).
"""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from PySide6.QtCore import QCoreApplication
from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtWidgets import QApplication, QCheckBox, QDialog, QMessageBox
from settings_sandbox import SettingsSandbox

from src.gui.theme import ColorThemeManager

APP = QApplication.instance() or QApplication([])
QFontDatabase.addApplicationFont(str(ROOT / 'src/qt/fonts/InterVariable.ttf'))
APP.setFont(QFont('Inter Variable'))

POSTERBOARD_PAGE = 2


class ResetButton(unittest.TestCase):
    def build_window(self):
        from src.devicemanagement.device_manager import DeviceManager
        from src.gui.main_window import MainWindow
        from src.gui.translator import Translator
        directory = tempfile.mkdtemp()
        sandbox = SettingsSandbox(Path(directory))
        self.addCleanup(sandbox.__exit__, None, None, None)
        make_settings = sandbox.__enter__()
        settings = make_settings('settings')
        previous = ColorThemeManager._inst
        ColorThemeManager._inst = ColorThemeManager()
        self.addCleanup(lambda: setattr(ColorThemeManager, '_inst', previous))
        manager = DeviceManager()
        manager.pref_manager.settings = settings
        with patch.object(MainWindow, 'refresh_devices'), \
             patch.object(MainWindow, '_load_last_preset'), \
             patch.object(MainWindow, '_register_tweak_autosave'), \
             patch('src.gui.main_window.DeviceMonitorThread.start'), \
             patch('PySide6.QtCore.QStandardPaths.writableLocation', return_value=directory):
            window = MainWindow(manager, Translator(APP, settings))
        self.addCleanup(window.deleteLater)
        window.show()
        APP.processEvents()
        return window

    def click_header_action(self, window, index, text):
        """Click the header's right-hand action labelled ``text``."""
        window.set_ios_page(index, animate=False)
        APP.processEvents()
        buttons = [b for b in window.ios_nav._right_buttons if b.text() == text]
        self.assertTrue(buttons, f'no header button {text!r} on page {index}')
        button = buttons[0]
        button.click()
        APP.processEvents()
        return button

    def restore_tweak_state(self):
        from src.tweaks.tweaks import TweakID, tweaks
        self.addCleanup(self._reset_tweak_state, tweaks[TweakID.PosterBoard])

    @staticmethod
    def _reset_tweak_state(tweak):
        tweak.resetModes = []
        tweak.full_reset = False

    def test_reset_action_opens_the_reset_dialog(self):
        from src.gui.ios.posterboard import IOSPosterboardPage

        window = self.build_window()
        page = window.ios_posterboard
        with patch.object(IOSPosterboardPage, '_reset_posterboard') as reset:
            self.click_header_action(window, POSTERBOARD_PAGE, 'Reset PosterBoard')
            reset.assert_called_once_with()

    def test_every_header_action_invokes_its_page_method(self):
        # The lazy lambdas return the page's bound method by *reference*; a
        # regression to that shape is invisible until the click is delivered.
        from src.gui.ios.passcode_theme import IOSPasscodeThemePage
        from src.gui.ios.posterboard import IOSPosterboardPage
        from src.gui.ios.templates import IOSTemplatesPage

        window = self.build_window()
        cases = (
            (POSTERBOARD_PAGE, 'Reset PosterBoard',
             IOSPosterboardPage, '_reset_posterboard'),
            (POSTERBOARD_PAGE, '+ Add Tendies',
             IOSPosterboardPage, 'show_add_tendies_dialog'),
            (11, '+ Theme', IOSPasscodeThemePage, 'choose_theme_dialog'),
            (14, '+ Import Templates', IOSTemplatesPage, 'show_add_templates_dialog'),
        )
        for index, text, owner, method in cases:
            with self.subTest(page=index, action=text):
                with patch.object(owner, method) as action:
                    self.click_header_action(window, index, text)
                    action.assert_called_once_with()

    def test_accepting_the_dialog_schedules_the_selected_modes(self):
        from src.tweaks.tweaks import TweakID, tweaks

        self.restore_tweak_state()
        window = self.build_window()
        page = window.ios_posterboard
        with patch.object(QDialog, 'exec', return_value=QDialog.DialogCode.Accepted), \
             patch.object(QMessageBox, 'information'):
            page._reset_posterboard()
        tweak = tweaks[TweakID.PosterBoard]
        self.assertEqual(tweak.resetModes,
                         ['Collections', 'Suggested Photos', 'Gallery Cache'])
        self.assertFalse(tweak.full_reset)

    def test_full_reset_wipes_everything(self):
        from src.tweaks.tweaks import TweakID, tweaks

        self.restore_tweak_state()
        window = self.build_window()
        page = window.ios_posterboard

        # A plain function is a descriptor, so patching the class attribute
        # binds the dialog — letting the fake tick "Full Reset" before it is
        # read.
        def check_full_reset(dialog):
            boxes = dialog.findChildren(QCheckBox)
            self.assertTrue(boxes, 'the reset dialog has no checkboxes')
            boxes[0].setChecked(True)  # "Full Reset ..." is the first row
            return QDialog.DialogCode.Accepted

        with patch.object(QDialog, 'exec', check_full_reset), \
             patch.object(QMessageBox, 'information'):
            page._reset_posterboard()
        tweak = tweaks[TweakID.PosterBoard]
        self.assertTrue(tweak.full_reset)
        self.assertEqual(tweak.resetModes, [])

    def test_cancelling_the_dialog_schedules_nothing(self):
        from src.tweaks.tweaks import TweakID, tweaks

        self.restore_tweak_state()
        window = self.build_window()
        page = window.ios_posterboard
        with patch.object(QDialog, 'exec', return_value=QDialog.DialogCode.Rejected):
            page._reset_posterboard()
        tweak = tweaks[TweakID.PosterBoard]
        self.assertEqual(tweak.resetModes, [])
        self.assertFalse(tweak.full_reset)


if __name__ == '__main__':
    unittest.main()