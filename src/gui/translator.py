import os
import sys

from PySide6.QtCore import QCoreApplication, QLibraryInfo, QLocale, QTranslator
from PySide6.QtWidgets import QApplication

from src.utils.settings import Settings

# Source text no catalog translates: used to make Qt consult every installed
# translator once on the main thread (see Translator._prime_translators).
_PRIME_PROBE = "__GoldenNugget_i18n_probe__"


class Translator:
    def __init__(self, app: QApplication, settings: Settings):
        self.app = app
        self.settings = settings
        self._installed_translators = []

    def get_saved_locale_code(self) -> str:
        saved = self.settings.value("locale_code", "", type=str)
        return saved if saved else self.system_locale_code()
    def system_locale_code(self) -> str:
        """Best matching app-locale code for the OS language (e.g. 'ru',
        'es_MX', 'zh_CN'); falls back to 'en'."""
        from src.gui.pages.main.settings import available_languages
        codes = set(available_languages.values())
        sys_locale = QLocale.system()
        name = sys_locale.name()  # e.g. "ru_RU", "es_MX", "zh_CN"
        if name in codes:
            return name
        base = sys_locale.languageToCode(sys_locale.language())
        if base in codes:
            return base
        return "en"
    def set_default_locale(self, code: str):
        QLocale.setDefault(QLocale(code))
    def set_new_language(self, code: str, restart: bool = False):
        from src.gui.live_translation import (
            apply_translatable_ui,
            collect_translatable_ui,
        )
        snapshot = collect_translatable_ui(self.app, self._disk_translations_path(), QLocale().name())
        if not code:
            self.settings.remove("locale_code")
            code = self.system_locale_code()
        else:
            self.settings.setValue("locale_code", code)
        # exec replaces this process without running QSettings destructors.
        # Flush the explicit choice (or removal for System) before restarting.
        self.settings.sync()
        self.set_default_locale(code)
        self.load_translations()
        self.app.setLayoutDirection(QLocale().textDirection())
        apply_translatable_ui(snapshot)
        if restart:
            os.execl(sys.executable, sys.executable, *sys.argv)

    def load_translations(self):
        for previous in self._installed_translators:
            self.app.removeTranslator(previous)
            previous.deleteLater()
        self._installed_translators = []
        qt_path = QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)
        qt_base = QTranslator(self.app)
        if qt_base.load(QLocale(), 'qtbase', '_', qt_path) and not qt_base.isEmpty():
            self.app.installTranslator(qt_base)
            self._installed_translators.append(qt_base)

        app_tr = self._load_app_translations()
        if app_tr is not None:
            self.app.installTranslator(app_tr)
            self._installed_translators.append(app_tr)

        self._prime_translators()

    def _prime_translators(self):
        """Make every installed translator safe to serve worker-thread calls.

        PySide6's generated ``QTranslator::translate`` wrapper lazily resolves
        whether the Python object overrides the virtual method; until it has
        run once on the main thread, that lookup acquires the GIL. Qt's QML
        loader calls ``qt_error_string()`` -> ``QCoreApplication::translate()``
        from its background ``QQmlThread`` during the first QML load, while the
        main thread holds the GIL inside ``QQuickWidget.setSource()`` — the
        background call then blocks on the GIL forever. Calling translate on
        the main thread once, with source text no catalog contains, visits all
        installed translators and completes the lookup there instead.
        """
        if self._installed_translators:
            QCoreApplication.translate("GoldenNugget", _PRIME_PROBE)

    def _load_app_translations(
        self, prefix='Nugget', resource_prefix=':/translations'
    ) -> "QTranslator | None":
        """Load the app's own ``Nugget_<locale>.qm`` catalog.

        Prefers the compiled-in resource (``:/translations/translations/Nugget_<loc>.qm``)
        built from the ``i18n/`` submodule into ``resources.rcc``, and falls back
        to an on-disk ``.qm`` in ``i18n/`` if present. Returns the live translator or None.
        """
        translator = QTranslator(self.app)
        try:
            # Compiled-in resource: ``:/translations/translations/Nugget_<loc>.qm``
            if (
                translator.load(QLocale(), 'translations/' + prefix, '_', resource_prefix)
                and not translator.isEmpty()
            ):
                return translator
        except Exception:
            pass
        disk = self._disk_translations_path()
        if os.path.isdir(disk):
            try:
                if translator.load(QLocale(), prefix, '_', disk) and not translator.isEmpty():
                    return translator
            except Exception:
                pass
        return None

    def _disk_translations_path(self) -> str:
        """Directory holding the app's translation catalogs (``i18n/`` submodule)."""
        base = getattr(sys, "_MEIPASS", os.path.join(os.path.dirname(__file__), "..", ".."))
        return os.path.join(base, "i18n")
