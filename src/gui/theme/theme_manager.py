import sys

from PySide6.QtCore import QEvent, QObject, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QGuiApplication, QPalette

from src.gui.theme.colors import ACCENT_PRESETS, ThemeColors
from src.gui.theme.profiles import detect_profile, profiles, resolve_colors
from src.gui.theme.styles import STYLES
from src.utils.settings import Settings


class ColorThemeManager(QObject):
    """Owns desktop profiles, OS color scheme and the persisted accent.

    Singleton accessed via ``ColorThemeManager.instance()``.
    Emits ``theme_changed`` whenever the accent (or the resulting palette)
    changes so connected widgets can re-render their stylesheets.
    """

    theme_changed = Signal()

    _inst = None

    def __init__(self, parent=None):
        super().__init__(parent)
        # Same keys the old QSettings store used, but persisted in the app's
        # own data folder (src.utils.settings reads the legacy plist once).
        self._settings = Settings("GoldenNugget")
        self._accent_name = self._settings.value("accent_color", "blue")
        self._custom_accent = self._settings.value('liquid/custom_accent', '#cfa55d')
        if self._accent_name not in ACCENT_PRESETS and self._accent_name != 'custom':
            self._accent_name = 'blue'
        self.detected = detect_profile()
        self.choice = self._settings.value("appearance/profile", "default", type=str)
        if self.choice != "auto" and self.choice not in profiles():
            self.choice = "default"
        self.mode = self._settings.value("appearance/mode", "dark", type=str)
        if self.mode not in ("light", "dark", "system"):
            self.mode = "dark"
        self._override = self._settings.value("appearance/override", self._accent_name != "blue", type=bool)
        self._applying = False
        self._scheme_pending = False
        self._colors = self._build_colors()
        self._revision = 0
        self._pinned_app = None

    @classmethod
    def instance(cls) -> "ColorThemeManager":
        if cls._inst is None:
            cls._inst = cls()
        return cls._inst

    # ---- current palette ------------------------------------------------

    @property
    def colors(self) -> ThemeColors:
        return self._colors

    @property
    def revision(self) -> int:
        return self._revision

    @property
    def accent_name(self) -> str:
        return self._accent_name

    def c(self, slot: str) -> str:
        """Shortcut: return the hex value for *slot* from the palette."""
        return getattr(self._colors, slot)

    # ---- switching -------------------------------------------------------

    @property
    def profile(self):
        return profiles()[self.detected if self.choice == "auto" else self.choice]

    @property
    def native_windows(self):
        return (sys.platform == "win32" and sys.getwindowsversion().build >= 22000
                and self.profile.key == "windows11"
                and QGuiApplication.platformName() == "windows")

    @property
    def style_tokens(self):
        return dict(vars(self.colors), button_radius=self.profile.metrics["button"],
                    mini_radius=self.profile.metrics["small"], card_radius=self.profile.metrics["card"])

    def choose(self, choice, mode):
        if choice != "auto" and choice not in profiles():
            return
        if mode not in ("light", "dark", "system"):
            return
        self.choice, self.mode = choice, mode
        self._settings.set_many({"appearance/profile": choice, "appearance/mode": mode})
        self._publish_colors()

    def reset_appearance(self):
        self._override = False
        self._accent_name = "blue"
        self._settings.set_many({"accent_color": "blue", "appearance/override": False})
        self.choose("default", "dark")

    def set_accent(self, name: str):
        if name not in ACCENT_PRESETS:
            return
        if name == self._accent_name and self._override:
            return
        self._accent_name = name
        self._override = True
        self._settings.set_many({"accent_color": name, "appearance/override": True})
        self._publish_colors()

    def set_custom_accent(self, value: str):
        color = QColor(value)
        if not color.isValid():
            return
        if self._accent_name == 'custom' and self._custom_accent == color.name():
            return
        self._custom_accent = color.name()
        self._accent_name = 'custom'
        self._override = True
        self._settings.set_many({'appearance/override': True, 'liquid/custom_accent': self._custom_accent,
                                 'accent_color': 'custom'})
        self._publish_colors()

    def _publish_colors(self):
        self._settings.sync()
        self._revision += 1
        self.apply_to_app()
        self.theme_changed.emit()

    def apply_to_app(self, app=None):
        """Unpin Qt for system mode and resolve the palette after the OS hint."""
        app = app or self._pinned_app or QGuiApplication.instance()
        if app is None:
            self._colors = self._build_colors()
            return
        if self._applying:
            return
        self._applying = True
        try:
            hints = app.styleHints()
            if self._pinned_app is not app:
                self._pinned_app = app
                if hasattr(hints, "colorSchemeChanged"):
                    hints.colorSchemeChanged.connect(self._on_system_scheme)
            scheme = {"light": Qt.ColorScheme.Light, "dark": Qt.ColorScheme.Dark,
                      "system": Qt.ColorScheme.Unknown}[self.mode]
            if hasattr(hints, "setColorScheme"):
                hints.setColorScheme(scheme)
            self._colors = self._build_colors()
            if hasattr(app, "setStyle"):
                from PySide6.QtWidgets import QStyleFactory
                target = "windows11" if self.native_windows else "Fusion"
                if getattr(self, "_widget_style", "Fusion") != target and target in QStyleFactory.keys():
                    app.setStyle(target)
                    self._widget_style = target
            app.setPalette(self.build_palette())
            if hasattr(app, "setStyleSheet"):
                sheet = STYLES["message_box"].format_map(self.style_tokens)
                if app.styleSheet() != sheet:
                    app.setStyleSheet(sheet)
        finally:
            self._applying = False

    def _on_system_scheme(self, scheme):
        if self._applying or self._scheme_pending or self is not ColorThemeManager._inst:
            return
        # Qt installs its native palette after this signal. Reapply ours next turn.
        self._scheme_pending = True
        QTimer.singleShot(0, self._refresh_scheme)

    def _refresh_scheme(self):
        self._scheme_pending = False
        if self is not ColorThemeManager._inst:
            return
        previous = self.colors
        self.apply_to_app()
        if previous != self.colors:
            self._revision += 1
            self.theme_changed.emit()

    # ---- QPalette for Fusion style ---------------------------------------

    def build_palette(self) -> QPalette:
        pal = QPalette()
        c = self._colors
        roles = {
            QPalette.ColorRole.Window: c.bg_primary,
            QPalette.ColorRole.WindowText: c.text_primary,
            QPalette.ColorRole.Base: c.bg_input,
            QPalette.ColorRole.AlternateBase: c.bg_tertiary,
            QPalette.ColorRole.ToolTipBase: c.bg_elevated,
            QPalette.ColorRole.ToolTipText: c.text_primary,
            QPalette.ColorRole.Text: c.text_primary,
            QPalette.ColorRole.Button: c.bg_secondary,
            QPalette.ColorRole.ButtonText: c.text_primary,
            QPalette.ColorRole.BrightText: c.error,
            QPalette.ColorRole.Link: c.accent,
            QPalette.ColorRole.LinkVisited: c.accent_pressed,
            QPalette.ColorRole.Highlight: c.selection,
            QPalette.ColorRole.HighlightedText: c.text_inverse,
            QPalette.ColorRole.PlaceholderText: c.text_secondary,
            QPalette.ColorRole.Light: c.bg_elevated,
            QPalette.ColorRole.Midlight: c.bg_tertiary,
            QPalette.ColorRole.Dark: c.border,
            QPalette.ColorRole.Mid: c.divider,
            QPalette.ColorRole.Shadow: c.border,
            QPalette.ColorRole.Accent: c.accent,
        }
        # Apply every role to inactive windows too: default Qt roles otherwise
        # leave pale text or dark native controls behind when focus changes.
        for group in (QPalette.ColorGroup.Active, QPalette.ColorGroup.Inactive,
                      QPalette.ColorGroup.Disabled):
            for role, value in roles.items():
                pal.setColor(group, role, QColor(value))
        for role in (QPalette.ColorRole.WindowText, QPalette.ColorRole.Text,
                     QPalette.ColorRole.ButtonText, QPalette.ColorRole.PlaceholderText,
                     QPalette.ColorRole.HighlightedText):
            pal.setColor(QPalette.ColorGroup.Disabled, role, QColor(c.text_disabled))
        pal.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Highlight, QColor(c.bg_tertiary))
        return pal

    # ---- helpers ---------------------------------------------------------

    @property
    def dark(self):
        if self.mode != "system":
            return self.mode == "dark"
        hints = QGuiApplication.styleHints() if QGuiApplication.instance() else None
        return not hints or hints.colorScheme() != Qt.ColorScheme.Light

    def preview_colors(self, profile) -> ThemeColors:
        if not self._override:
            return resolve_colors(profile, self.dark, None)
        if self._accent_name == 'custom':
            color = QColor(self._custom_accent)
            accent, hover, pressed = color.name(), color.lighter(115).name(), color.darker(115).name()
        else:
            accent, hover, pressed = ACCENT_PRESETS[self._accent_name]
        return resolve_colors(profile, self.dark, (accent, hover, pressed))

    def _build_colors(self) -> ThemeColors:
        return self.preview_colors(self.profile)

    def accent_hex(self) -> str:
        """Return the current accent as a ``"#rrggbb"`` string."""
        return self._colors.accent

    def accent_rgb(self) -> tuple:
        q = QColor(self._colors.accent)
        return (q.red(), q.green(), q.blue())


class _VisibleThemeConnection(QObject):
    def __init__(self, widget):
        super().__init__(widget)
        self._widget = widget
        self._dirty = False
        widget.installEventFilter(self)
        ColorThemeManager.instance().theme_changed.connect(self._apply)

    def _apply(self):
        if not self._widget.isVisible():
            self._dirty = True
            return
        self._dirty = False
        self._widget._retheme()

    def eventFilter(self, watched, event):
        if event.type() == QEvent.Show and self._dirty:
            self._apply()
        return super().eventFilter(watched, event)


def connect_visible_theme(widget):
    _VisibleThemeConnection(widget)
