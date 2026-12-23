from PySide6.QtCore import QEvent, QObject, Qt, Signal
from PySide6.QtGui import QColor, QGuiApplication, QPalette

from src.gui.theme.colors import DARK, ThemeColors
from src.gui.theme.styles import STYLES


class ColorThemeManager(QObject):
    """Holds the single fixed application palette.

    Singleton accessed via ``ColorThemeManager.instance()``. The palette is not
    user-customizable; ``theme_changed`` is kept for widgets that connect to it.
    """

    theme_changed = Signal()

    _inst = None

    def __init__(self, parent=None):
        super().__init__(parent)
        self._colors = DARK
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

    def c(self, slot: str) -> str:
        """Shortcut: return the hex value for *slot* from the palette."""
        return getattr(self._colors, slot)

    # ---- keeping the OS out ----------------------------------------------

    def apply_to_app(self, app=None):
        """Apply the palette and pin Qt's colour scheme to dark.

        The app never follows the OS appearance. Without the pin, Qt hands
        native parts (Windows/macOS title bars, system dialogs) to the OS
        scheme and re-resolves the palette when the OS switches between
        light and dark. Pinning keeps them dark; if a platform still reports
        a different scheme, the palette and pin are applied again.
        """
        app = app or self._pinned_app or QGuiApplication.instance()
        if app is None:
            return
        hints = app.styleHints()
        if hasattr(hints, "setColorScheme"):  # Qt 6.8+
            hints.setColorScheme(self._qt_scheme())
        app.setPalette(self.build_palette())
        # QMessageBox builds its own buttons inside Qt, so the only way to give
        # them the shared look is an application sheet. It holds nothing but
        # ``QMessageBox QPushButton`` selectors, which cannot match a control
        # outside a message box (a blanket QPushButton rule would repaint the
        # hand-drawn switches and liquid CTAs).
        if hasattr(app, "setStyleSheet"):
            app.setStyleSheet(STYLES["message_box"].format_map(
                self._colors.__dict__))
        if self._pinned_app is not app:
            self._pinned_app = app
            if hasattr(hints, "colorSchemeChanged"):
                hints.colorSchemeChanged.connect(self._on_system_scheme)

    def _qt_scheme(self):
        return Qt.ColorScheme.Dark

    def _on_system_scheme(self, scheme):
        # Only the live singleton answers; a replaced manager (tests, reloads)
        # must not fight it over the scheme.
        if ColorThemeManager._inst is self and scheme != self._qt_scheme():
            self.apply_to_app()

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
