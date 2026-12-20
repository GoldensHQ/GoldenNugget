"""QML-rendered Tweaks page.

The page used to create one Qt card (label, description, switch, star, info
button) per registry row — around 350 widgets before the page could be shown.
Here the rows live in :class:`TweakListModel` and are drawn by a QML
``ListView`` that recycles a dozen delegates, so opening and filtering the page
costs almost nothing. All behavior (saving switches, warnings, dialogs,
favorites) stays in Python.

The widget API matches ``IOSTweaksPage``/``IOSSectionPage`` consumers:
``rebuild()``, ``prepare_content()``, ``_retheme()``,
``set_force_solarium_fallback_visible()``.
"""
# QML-MIGRATION (host to be rewritten): content is QML; the QtWidgets host/chrome -> QtQuick/QML. See docs/QML_MIGRATION.md.


from __future__ import annotations

import os
import sys

from PySide6.QtCore import QCoreApplication, Qt, QTimer, QUrl
from PySide6.QtGui import QColor
from PySide6.QtQuickWidgets import QQuickWidget
from PySide6.QtWidgets import (
    QBoxLayout,
    QDialog,
    QHBoxLayout,
    QVBoxLayout,
    QWidget,
)

from src.gui.ios.compat import device_family, is_tweak_compatible
from src.gui.ios.components import (
    IOSSearchField,
    IOSSegmentedFilter,
    NumberInputDialog,
    TextInputDialog,
)
from src.gui.ios.tweak_categories import (
    BOTTOM_TWEAK_CATEGORIES,
    SPRINGBOARD_GROUPS,
    TWEAK_CATEGORY_ORDER,
    tweak_category,
)
from src.gui.ios.tweaks_model import (
    HEADER,
    TWEAK,
    TweakIconProvider,
    TweakListModel,
    TweakRow,
)
from src.gui.theme import ColorThemeManager
from src.tweaks.hidden import current_hidden_feature_names
from src.tweaks.registry import (
    SECTION_FEATURES,
    SPECS_BY_ID,
    SPECS_BY_SECTION,
    Kind,
    Section,
)
from src.tweaks.tweak_loader import load_plist_tweaks
from src.tweaks.tweaks import TweakID, tweaks

_SEARCH_STYLE_MARGIN = 240


def _hidden_sections() -> set:
    hidden = current_hidden_feature_names()
    return {section for section, feature in SECTION_FEATURES.items() if feature in hidden}


def _qml_path() -> str:
    base = getattr(sys, "_MEIPASS", None)
    if base:
        return os.path.join(base, "src", "gui", "qml", "tweak_list.qml")
    return os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "qml", "tweak_list.qml")


class TweakListView(QWidget):
    """``QQuickWidget`` host: model, theme palette and empty hint."""

    def __init__(self, model: TweakListModel, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self._model = model
        self._quick = QQuickWidget(self)
        self._quick.setResizeMode(QQuickWidget.ResizeMode.SizeRootObjectToView)
        engine = self._quick.engine()
        engine.addImageProvider("tweakicon", TweakIconProvider())
        context = engine.rootContext()
        context.setContextProperty("tweakModel", model)
        self._icon_version = 0
        context.setContextProperty("iconVersion", self._icon_version)
        context.setContextProperty("emptyHint", "")
        context.setContextProperty("themePalette", self._palette())
        self._guide_counts = (0, 0)
        for key in ("guideTitle", "guideDescription", "guideFavorite",
                    "guideCautions", "guideEnabled", "guideDisabled"):
            context.setContextProperty(key, "")
        self._quick.setSource(QUrl.fromLocalFile(_qml_path()))
        layout.addWidget(self._quick)
        self._apply_clear_color()

    def _palette(self) -> dict:
        colors = ColorThemeManager.instance().colors
        return {
            "bg": colors.bg_primary,
            "card": colors.bg_secondary,
            "chip": colors.bg_tertiary,
            "text": colors.text_primary,
            "muted": colors.text_secondary,
            "border": colors.border,
            "success": colors.success,
            "accent": colors.accent,
            "track": colors.bg_tertiary,
            "badge": "#c62828",
        }

    def _apply_clear_color(self) -> None:
        self._quick.setClearColor(QColor(ColorThemeManager.instance().colors.bg_primary))

    def apply_theme(self) -> None:
        context = self._quick.engine().rootContext()
        context.setContextProperty("themePalette", self._palette())
        self._icon_version += 1
        context.setContextProperty("iconVersion", self._icon_version)
        self._apply_clear_color()

    def set_empty_hint(self, text: str) -> None:
        self._quick.engine().rootContext().setContextProperty("emptyHint", text)

    def set_whole_card_toggle(self, enabled: bool) -> None:
        self._model._set_whole_card_toggle(bool(enabled))

    def set_guide(self, title: str, description: str, favorite: str,
                  cautions: str) -> None:
        """Text of the "Tweaks Information" card in the list header."""
        context = self._quick.engine().rootContext()
        context.setContextProperty("guideTitle", title)
        context.setContextProperty("guideDescription", description)
        context.setContextProperty("guideFavorite", favorite)
        context.setContextProperty("guideCautions", cautions)
        self.set_guide_counts(*self._guide_counts)

    def jump_to_row(self, row: int) -> None:
        """Scroll the QML list so the row sits at its top.

        The list is a child of the root Item and does not answer to Python
        directly, so the row is handed over as a property the QML side acts
        on (see ``jumpTarget`` in tweak_list.qml).
        """
        root = self._quick.rootObject()
        if root is None:
            return
        root.setProperty("jumpTarget", int(row))

    def set_guide_counts(self, enabled: int, total: int) -> None:
        self._guide_counts = (enabled, total)
        context = self._quick.engine().rootContext()
        context.setContextProperty("guideEnabled", str(self.tr("Enabled: {0}")).format(enabled))
        context.setContextProperty("guideDisabled", str(self.tr("Disabled: {0}")).format(total - enabled))


class QmlTweaksContent(QWidget):
    """Search, guide card and the QML list — the body of the Tweaks page."""

    def __init__(self, window, sections=None, parent=None):
        super().__init__(parent)
        self.window = window
        self.sections = sections
        self._rows: list[TweakRow] = []
        self._solarium_visible = None
        self._tweak_info_dialog = None

        from src.controllers.favorites import TweakFavorites
        self._favorites = TweakFavorites.instance()
        load_plist_tweaks()

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        top = QVBoxLayout()
        top.setContentsMargins(16, 16, 16, 8)
        top.setSpacing(10)

        self.search = IOSSearchField(self)
        self.search.setPlaceholderText(QCoreApplication.translate("Nugget", "Search tweaks…"))
        self.search.setAccessibleName(self.search.placeholderText())
        self.filter_control = IOSSegmentedFilter([
            (QCoreApplication.translate("Nugget", "All"), "all"),
            (QCoreApplication.translate("Nugget", "Enabled"), "enabled"),
            (QCoreApplication.translate("Nugget", "Disabled"), "disabled"),
            (QCoreApplication.translate("Nugget", "Favorites"), "favorites"),
        ], self)
        self.filter_control.setAccessibleName(
            QCoreApplication.translate("Nugget", "Tweak filter"))
        self._search_row = QHBoxLayout()
        self._search_row.setContentsMargins(0, 0, 0, 0)
        self._search_row.setSpacing(8)
        self._search_row.addWidget(self.search, 1)
        self._search_row.addWidget(self.filter_control)
        top.addLayout(self._search_row)

        layout.addLayout(top)

        self.model = TweakListModel(self)
        self.view = TweakListView(self.model, self)
        layout.addWidget(self.view, 1)
        # The guide sits in the QML list header, so it scrolls away with the
        # tweak rows instead of staying pinned above them.
        self.view.set_guide(
            self.tr("Tweaks Information"),
            self.tr("Each card explains what its setting changes. "
                    "Turn it on, then Apply Changes to send it to your device."),
            self.tr("Save to Favorites"),
            self.tr("Compatibility and cautions"))

        self.search.connect_filter(self._apply_filter)
        self.filter_control.currentIndexChanged.connect(self._apply_filter)
        self._favorites.changed.connect(self._on_favorites_changed)
        ColorThemeManager.instance().theme_changed.connect(self._retheme)
        self._retheme()
        self._sync_whole_card_toggle()

    # ---------- lifecycle ----------

    def showEvent(self, event):
        super().showEvent(event)
        self._fit_search_row()
        if not self._rows:
            self.rebuild()
        else:
            self.refresh_from_state()
        QTimer.singleShot(0, self._offer_untested_tweaks)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._fit_search_row(event.size().width())

    def prepare_content(self, *, finish=True):
        if not self._rows:
            self.rebuild()

    def rebuild(self):
        self._rows = self._build_rows()
        self.model.set_rows(self._rows)
        self._refresh_counts()
        self._apply_filter()
        # The categories a device supports decide which category pills the
        # shared header offers, so a rebuild (device change) must refresh it.
        pages = getattr(self.window, "ios_pages", None)
        if pages is not None and hasattr(self.window, "ios_nav"):
            current = pages.currentWidget()
            if current is not None and current.isAncestorOf(self):
                QTimer.singleShot(0, lambda: self.window._update_shared_nav(
                    pages.currentIndex()))

    # ---------- shared header category pills ----------

    def nav_categories(self) -> list:
        """``(title, jump)`` pairs for the header's category pills.

        The rows are drawn by QML, so the page has no section widgets for
        ``MainWindow._page_section_targets`` to find; the header asks here
        instead. Each pill carries its category name, not a row index, because
        a filter change renumbers the visible rows after the pills are built.
        """
        if not self._rows:
            self.prepare_content()
        categories: list = []
        seen = set()
        for row in self.model.rows():
            if row.kind != HEADER or row.category in seen:
                continue
            seen.add(row.category)
            categories.append((row.title, lambda name=row.category:
                               self.jump_to_category(name)))
        return categories

    def jump_to_category(self, category: str) -> None:
        for index, row in enumerate(self.model.rows()):
            if row.kind == HEADER and row.category == category:
                self.view.jump_to_row(index)
                return

    def refresh_from_state(self):
        favorites = set(self._favorites.names())
        for row in self._rows:
            if row.kind != TWEAK:
                continue
            tweak = tweaks.get(row.tweak_id)
            if tweak is None:
                continue
            row.checked = bool(tweak.enabled)
            row.favorite = row.tweak_id.name in favorites
            spec = SPECS_BY_ID.get(row.tweak_id)
            if spec is not None and spec.unavailable_reason:
                row.enabled = row.checked
            self._sync_value(row, tweak, spec)
        self.model.refresh_all()
        self._refresh_counts()

    # ---------- rows ----------

    def _build_rows(self) -> list[TweakRow]:
        try:
            device_version = self.window.device_manager.get_current_device_version()
        except Exception:
            device_version = ""
        try:
            device_model = self.window.device_manager.get_current_device_model() or ""
        except Exception:
            device_model = ""
        is_iphone = device_family(device_model) == "iphone"
        favorites = set(self._favorites.names())

        sections = (self.sections if self.sections is not None else list(Section))
        hidden = _hidden_sections()
        groups: list[tuple[str, list]] = []
        for section in sections:
            if section in hidden:
                continue
            categories: dict[str, list] = {}
            for spec in SPECS_BY_SECTION[section]:
                categories.setdefault(tweak_category(spec), []).append(spec)
            if section == Section.SPRINGBOARD:
                ordered = {name: categories[name] for name in SPRINGBOARD_GROUPS
                           if name in categories}
                ordered.update({name: rows for name, rows in categories.items()
                                if name not in ordered})
                categories = ordered
            groups.extend(categories.items())

        combined: dict[str, list] = {}
        for category, specs in groups:
            combined.setdefault(category, []).extend(specs)
        ordered_groups = [(name, combined.pop(name)) for name in TWEAK_CATEGORY_ORDER
                          if name in combined]
        remaining = list(combined.items())
        normal = [group for group in ordered_groups if group[0] not in BOTTOM_TWEAK_CATEGORIES]
        bottom = [group for group in ordered_groups if group[0] in BOTTOM_TWEAK_CATEGORIES]
        ordered_groups = normal + remaining + bottom

        rows: list[TweakRow] = []
        for category, specs in ordered_groups:
            if category == "Camera & Buttons":
                specs.sort(key=lambda spec: spec.id != TweakID.SBCoverSheetUseDefaultsValuesForCameraPrewarm)
            compatible = [spec for spec in specs
                          if is_tweak_compatible(spec.id, device_version, is_iphone, device_model)]
            if not compatible:
                continue
            title = QCoreApplication.translate("Nugget", category)
            rows.append(TweakRow(HEADER, category=category, title=title))
            for spec in compatible:
                row = self._row_for_spec(spec, category, favorites)
                if row is not None:
                    rows.append(row)
        return rows

    def _row_for_spec(self, spec, category, favorites) -> TweakRow | None:
        from src.gui.ios.feature_news import control_title

        tweak = tweaks.get(spec.id)
        if tweak is None:
            return None
        title = control_title(QCoreApplication.translate("Nugget", spec.title))
        subtitle = (QCoreApplication.translate("Nugget", spec.description)
                    if spec.description else "")
        from src.tweaks.tweak_classes import TriStateBooleanPlistTweak
        tristate = isinstance(tweak, TriStateBooleanPlistTweak)
        editable = tristate or spec.kind in (Kind.TEXT, Kind.NUMBER)
        row = TweakRow(
            TWEAK,
            category=category,
            tweak_id=spec.id,
            title=title,
            subtitle=subtitle,
            checked=bool(tweak.enabled),
            enabled=not spec.unavailable_reason or bool(tweak.enabled),
            favorite=spec.id.name in favorites,
            editable=editable,
            search=" ".join((title, subtitle, spec.id.name, category)).casefold(),
        )
        self._sync_value(row, tweak, spec)
        try:
            from src.controllers.feature_news import FeatureNews
            row.new = bool(FeatureNews.instance().remaining("tweak:" + spec.id.name))
        except Exception:
            row.new = False
        return row

    def _sync_value(self, row: TweakRow, tweak, spec) -> None:
        from src.tweaks.tweak_classes import TriStateBooleanPlistTweak

        if spec is not None and spec.unavailable_reason:
            row.value = self.tr("Unavailable — needs verification")
            row.editable = True
            return
        if isinstance(tweak, TriStateBooleanPlistTweak):
            row.value = "Disabled" if tweak.state is False else "Enabled"
            row.editable = True
            return
        if spec is None:
            return
        if spec.kind == Kind.TEXT:
            value = tweak.value
            row.value = "Not set" if value is None else (str(value) or "Empty")
        elif spec.kind == Kind.NUMBER:
            value = tweak.value
            if value is None:
                row.value = "Not set"
            elif spec.reset_value is not None and value == spec.reset_value:
                row.value = self.tr("Remove override")
            else:
                try:
                    row.value = f"{float(value):g}"
                except (TypeError, ValueError):
                    row.value = str(value)

    def row_allowed(self, row: TweakRow) -> bool:
        if (row.tweak_id == TweakID.ForceSolariumFallback
                and self._solarium_visible is False):
            return False
        return True

    # ---------- actions from the list ----------

    def on_row_toggled(self, row: TweakRow, checked: bool) -> None:
        from src.gui.dialogs.confirmation import ask_confirmation
        from src.tweaks.tweak_classes import TriStateBooleanPlistTweak

        tweak = tweaks.get(row.tweak_id)
        spec = SPECS_BY_ID.get(row.tweak_id)
        if tweak is None:
            return
        if checked:
            warning = ""
            if row.tweak_id == TweakID.DisableSystemAperture:
                warning = self.tr(
                    "This may change Dynamic Island, the status bar and Live Activities. "
                    "Removing the black background is not confirmed. "
                    "Test this with Disable Dynamic Island switched off. "
                    "Turn off and apply again to undo.")
            elif spec is not None and spec.experimental and spec.warning:
                warning = QCoreApplication.translate("Nugget", spec.warning)
            if warning and not ask_confirmation(
                    self, row.title, warning,
                    self.tr("Enable experiment"), destructive=True):
                row.checked = False
                self.model.refresh_row(row)
                return
            if spec is not None and spec.kind in (Kind.TEXT, Kind.NUMBER) and tweak.value is None:
                tweak.set_value(spec.value, toggle_enabled=False)
        tweak.set_enabled(checked)
        if checked and spec is not None and spec.exclusive_with is not None:
            peer = tweaks.get(spec.exclusive_with)
            if peer is not None:
                peer.set_enabled(False)
            for candidate in self._rows:
                if candidate.tweak_id == spec.exclusive_with:
                    candidate.checked = False
                    self.model.refresh_row(candidate)
        row.checked = bool(tweak.enabled)
        if spec is not None and spec.unavailable_reason:
            row.enabled = row.checked
        if isinstance(tweak, TriStateBooleanPlistTweak):
            row.value = "Disabled" if tweak.state is False else "Enabled"
        self.model.refresh_row(row)
        self._refresh_counts()

    def on_row_favorite(self, row: TweakRow) -> None:
        self._favorites.set_favorite(row.tweak_id.name, not row.favorite)

    def on_row_info(self, row: TweakRow) -> None:
        from src.gui.dialogs.tweak_info import TweakInfoDialog

        spec = SPECS_BY_ID.get(row.tweak_id)
        if spec is None:
            return
        previous = self._tweak_info_dialog
        if previous is not None:
            try:
                previous.close()
            except RuntimeError:
                pass
        dialog = TweakInfoDialog(spec, self)
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self._tweak_info_dialog = dialog
        dialog.finished.connect(lambda: setattr(self, "_tweak_info_dialog", None))
        dialog.show()

    def on_row_edit(self, row: TweakRow) -> None:
        from src.gui.dialogs.confirmation import ask_confirmation
        from src.tweaks.tweak_classes import TriStateBooleanPlistTweak

        spec = SPECS_BY_ID.get(row.tweak_id)
        tweak = tweaks.get(row.tweak_id)
        if spec is None or tweak is None or spec.unavailable_reason:
            return
        if isinstance(tweak, TriStateBooleanPlistTweak):
            from awesomeui.liquid.choice_editor import ChoiceDialog
            dialog = ChoiceDialog(
                [("Disabled", False, True, None), ("Enabled", True, True, None)],
                tweak.state, self)
            if dialog.exec() != QDialog.DialogCode.Accepted:
                return
            tweak.set_state(dialog.get_value())
        elif spec.kind == Kind.TEXT:
            saved = tweak.value
            current = "" if saved is None else str(saved)
            dialog = TextInputDialog(
                row.title, current, self,
                bundle_identifier=bool(spec.bundle_identifier))
            if dialog.exec() != QDialog.DialogCode.Accepted:
                return
            value = dialog.get_value()
            if value and spec.warning and not ask_confirmation(
                    self, row.title, QCoreApplication.translate("Nugget", spec.warning),
                    self.tr("Save experimental value"), destructive=True):
                return
            tweak.set_value(value, toggle_enabled=False)
        elif spec.kind == Kind.NUMBER:
            saved = tweak.value
            current = 0 if saved is None else saved
            dialog = NumberInputDialog(
                row.title, current, spec.min_value, spec.max_value, self,
                step=spec.step)
            if dialog.exec() != QDialog.DialogCode.Accepted:
                return
            value = dialog.get_value()
            if spec.warning and not ask_confirmation(
                    self, row.title, QCoreApplication.translate("Nugget", spec.warning),
                    self.tr("Save experimental value"), destructive=True):
                return
            tweak.set_value(value, toggle_enabled=False)
        else:
            return
        self._sync_value(row, tweak, spec)
        row.checked = bool(tweak.enabled)
        self.model.refresh_row(row)
        self._refresh_counts()

    def _on_favorites_changed(self):
        favorites = set(self._favorites.names())
        for row in self._rows:
            if row.kind == TWEAK:
                row.favorite = row.tweak_id.name in favorites
        self.model.refresh_all()
        self._apply_filter()

    # ---------- filtering / counts / theme ----------

    def _apply_filter(self, *_args):
        self.model.set_filter(self.search.text(), self.filter_control.currentData())
        narrowed = bool(self.search.text().strip()) or self.filter_control.currentData() != "all"
        self.view.set_empty_hint(
            self.tr("No matching tweaks") if narrowed else self.tr("No tweaks for this device"))
        self._fit_search_row()

    def _fit_search_row(self, width: int | None = None):
        """Put the filter beside the search, or under it when the page is narrow.

        Runs again on every resize: the first decision is made while the page
        still has no real width, and without the re-run the filter stayed on
        its own row (stretched to the full page width) until a segment was
        clicked. Stacked, the filter keeps its own width and stays left.
        """
        available = self.width() if width is None else width
        if available <= 0:
            return
        margins = self._search_row.contentsMargins()
        filter_width = max(self.filter_control.sizeHint().width(),
                           self.filter_control.minimumWidth())
        required = (margins.left() + margins.right() + _SEARCH_STYLE_MARGIN
                    + self._search_row.spacing() + filter_width)
        stacked = available < required
        self._search_row.setDirection(
            QBoxLayout.Direction.TopToBottom if stacked
            else QBoxLayout.Direction.LeftToRight)
        self._search_row.setStretch(0, 0 if stacked else 1)
        self._search_row.setAlignment(
            self.filter_control, Qt.AlignmentFlag.AlignLeading if stacked
            else Qt.AlignmentFlag(0))

    def _refresh_counts(self):
        enabled_by_category: dict[str, list[int]] = {}
        guide_enabled = guide_total = 0
        for row in self._rows:
            if row.kind != TWEAK:
                continue
            counts = enabled_by_category.setdefault(row.category, [0, 0])
            counts[1] += 1
            if row.checked:
                counts[0] += 1
            if row.tweak_id != TweakID.ForceSolariumFallback or self._solarium_visible is not False:
                guide_total += 1
                if row.checked:
                    guide_enabled += 1
        for row in self._rows:
            if row.kind != HEADER:
                continue
            enabled, total = enabled_by_category.get(row.category, [0, 0])
            row.subtitle = QCoreApplication.translate(
                "Nugget", "{0} of {1} enabled").format(enabled, total)
        self.model.refresh_all()
        self.view.set_guide_counts(guide_enabled, guide_total)

    def refresh_section_counts(self):
        self._refresh_counts()

    def set_force_solarium_fallback_visible(self, visible: bool):
        self._solarium_visible = visible
        self.model.set_filter(self.search.text(), self.filter_control.currentData())
        self._refresh_counts()

    def _retheme(self):
        try:
            self.view.apply_theme()
            self.filter_control._retheme()
        except RuntimeError:
            pass

    def _sync_whole_card_toggle(self):
        enabled = False
        try:
            enabled = bool(
                self.window.settings.value("tweak_click_anywhere", False, type=bool))
        except Exception:
            enabled = False
        self.view.set_whole_card_toggle(enabled)

    def set_whole_card_toggle(self, enabled: bool) -> None:
        self.view.set_whole_card_toggle(bool(enabled))

    def _offer_untested_tweaks(self):
        from src.devicemanagement.constants import Version
        from src.gui.dialogs.confirmation import ConfirmationDialog
        from src.gui.ios.compat import _parse_version

        if not self.isVisible():
            return
        version = self.window.device_manager.get_current_device_version()
        try:
            if not Version("26") <= _parse_version(version) < Version("27"):
                return
        except ValueError:
            return
        if (self.window.settings.value("enable_incompatible_tweaks", False, type=bool)
                or self.window.settings.value("incompatible_tweaks_choice_done", False, type=bool)
                or getattr(self.window, "_untested_tweaks_prompt_shown", False)):
            return
        self.window._untested_tweaks_prompt_shown = True
        dialog = ConfirmationDialog(
            self.window, self.tr("This is not all tweaks"),
            self.tr("You can get more but they are untested with your iOS version\n"
                    "You can always change your mind in settings"),
            self.tr("Enable incompatible tweaks"))
        dialog.cancel_btn.setText(self.tr("No"))
        enabled = dialog.exec() == QDialog.DialogCode.Accepted
        self.window.settings.set_many({
            "enable_incompatible_tweaks": enabled,
            "incompatible_tweaks_choice_done": True,
        })
        self.window.settings.sync()
        dialog.deleteLater()
        if enabled:
            self.rebuild()
