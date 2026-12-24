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


from __future__ import annotations

from PySide6.QtCore import (
    Property,
    QCoreApplication,
    QObject,
    Qt,
    QTimer,
    Signal,
    Slot,
)
from PySide6.QtWidgets import QDialog

from awesomeui.liquid.controls import PAGE_BOTTOM_INSET
from src.gui.ios.compat import device_family, is_tweak_compatible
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
from src.gui.qml_support import QmlPage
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


def _tr(text: str) -> str:
    return QCoreApplication.translate("Nugget", text)


def _hidden_sections() -> set:
    hidden = current_hidden_feature_names()
    return {section for section, feature in SECTION_FEATURES.items() if feature in hidden}


class TweakPageController(QObject):
    """Search / filter state for the QML toolbar."""

    filterChanged = Signal()

    def __init__(self, owner, parent=None):
        super().__init__(parent)
        self._owner = owner

    @Slot(str)
    def search(self, text: str) -> None:
        self._owner._set_search(text)

    @Slot(str)
    def setFilter(self, mode: str) -> None:
        self._owner._set_filter(mode)

    @Property(str, notify=filterChanged)
    def filterMode(self) -> str:
        return self._owner._filter_mode

    def notify_filter(self) -> None:
        self.filterChanged.emit()


class QmlTweaksContent(QmlPage):
    """Search, guide card and the QML list — the body of the Tweaks page."""

    def __init__(self, window, sections=None, parent=None):
        self.window = window
        self.sections = sections
        self._rows: list[TweakRow] = []
        self._solarium_visible = None
        self._tweak_info_dialog = None
        self._query = ""
        self._filter_mode = "all"
        # Compatibility with callers that probed the old widget build.
        self._inner = None
        self._icon_version = 0
        self._guide_counts = (0, 0)

        from src.controllers.favorites import TweakFavorites
        self._favorites = TweakFavorites.instance()
        load_plist_tweaks()

        self.model = TweakListModel(self)
        self.controller = TweakPageController(self)
        super().__init__(
            window.ios_pages.qml_engine(),
            "tweak_list.qml",
            {
                "tweakModel": self.model,
                "tweakController": self.controller,
                "iconVersion": self._icon_version,
                "emptyHint": "",
                "searchPlaceholder": _tr("Search tweaks…"),
                "filterOptions": [
                    {"label": _tr("All"), "mode": "all"},
                    {"label": _tr("Enabled"), "mode": "enabled"},
                    {"label": _tr("Disabled"), "mode": "disabled"},
                    {"label": _tr("Favorites"), "mode": "favorites"},
                ],
                "guideTitle": _tr("Tweaks Information"),
                "guideDescription": _tr(
                    "Each card explains what its setting changes. "
                    "Turn it on, then Apply Changes to send it to your device."),
                "guideFavorite": _tr("Save to Favorites"),
                "guideCautions": _tr("Compatibility and cautions"),
                "guideEnabled": "",
                "guideDisabled": "",
                "bottomInset": PAGE_BOTTOM_INSET,
            },
            parent,
            clear_color="bg_primary",
            image_providers={"tweakicon": TweakIconProvider()},
        )
        self._favorites.changed.connect(self._on_favorites_changed)
        ColorThemeManager.instance().theme_changed.connect(self._retheme)
        self._retheme()
        self._sync_whole_card_toggle()

    # ---------- lifecycle ----------

    def on_shown(self):
        super().on_shown()
        if not self._rows:
            self.rebuild()
        else:
            self.refresh_from_state()
        QTimer.singleShot(0, self._offer_untested_tweaks)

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
            if current is self:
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
                self.jump_to_row(index)
                return

    def jump_to_row(self, row: int) -> None:
        """Scroll the QML list so the row sits at its top."""
        root = self.item
        if root is None:
            return
        root.setProperty("jumpTarget", int(row))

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
            title = _tr(category)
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
        title = control_title(_tr(spec.title))
        subtitle = _tr(spec.description) if spec.description else ""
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
            row.value = _tr("Unavailable — needs verification")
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
                row.value = _tr("Remove override")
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
                warning = _tr(spec.warning)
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
        dialog = TweakInfoDialog(spec, self.window)
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self._tweak_info_dialog = dialog
        dialog.finished.connect(lambda: setattr(self, "_tweak_info_dialog", None))
        dialog.show()

    def _bottom_card(self):
        dock = getattr(self.window, "bottom_navigation", None)
        return getattr(dock, "bottom_card", None)

    def on_row_edit(self, row: TweakRow) -> None:
        from src.gui.dialogs.confirmation import ask_confirmation
        from src.tweaks.tweak_classes import TriStateBooleanPlistTweak

        spec = SPECS_BY_ID.get(row.tweak_id)
        tweak = tweaks.get(row.tweak_id)
        if spec is None or tweak is None or spec.unavailable_reason:
            return
        card = self._bottom_card()
        if card is None:
            return
        if isinstance(tweak, TriStateBooleanPlistTweak):
            state, ok = card.choose(
                row.title, "",
                [(_tr("Disabled"), False), (_tr("Enabled"), True)],
                tweak.state,
                confirm_text=_tr("OK"), cancel_text=_tr("Cancel"))
            if not ok:
                return
            tweak.set_state(state)
        elif spec.kind == Kind.TEXT:
            saved = tweak.value
            current = "" if saved is None else str(saved)
            options = {}
            hint = ""
            if spec.bundle_identifier:
                from src.tweaks.preference_validation import BUNDLE_IDENTIFIER_PATTERN
                options = {
                    "pattern": BUNDLE_IDENTIFIER_PATTERN,
                    "max_length": 255,
                    "placeholder": "com.example.app",
                }
                hint = _tr("Leave empty to remove this app override.")
            value, ok = card.prompt(
                row.title, "", initial=current, hint=hint,
                confirm_text=_tr("OK"), cancel_text=_tr("Cancel"),
                **options)
            if not ok:
                return
            if value and spec.warning and not ask_confirmation(
                    self, row.title, _tr(spec.warning),
                    self.tr("Save experimental value"), destructive=True):
                return
            tweak.set_value(value, toggle_enabled=False)
        elif spec.kind == Kind.NUMBER:
            saved = tweak.value
            current = 0 if saved is None else saved
            value, ok = card.prompt(
                row.title, "", initial=f"{current:g}",
                number=(spec.min_value, spec.max_value), step=spec.step,
                hint=_tr("Range: {0} – {1} · Step: {2}").format(
                    f"{spec.min_value:g}", f"{spec.max_value:g}",
                    f"{spec.step:g}"),
                confirm_text=_tr("OK"), cancel_text=_tr("Cancel"))
            if not ok:
                return
            if spec.warning and not ask_confirmation(
                    self, row.title, _tr(spec.warning),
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

    def _set_search(self, text: str) -> None:
        self._query = text or ""
        self._apply_filter()

    def _set_filter(self, mode: str) -> None:
        self._filter_mode = mode or "all"
        self._apply_filter()
        self.controller.notify_filter()

    def _apply_filter(self, *_args):
        self.model.set_filter(self._query, self._filter_mode)
        narrowed = bool(self._query.strip()) or self._filter_mode != "all"
        self.set_empty_hint(
            self.tr("No matching tweaks") if narrowed
            else self.tr("No tweaks for this device"))

    def set_empty_hint(self, text: str) -> None:
        self.set_property("emptyHint", text)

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
            row.subtitle = _tr("{0} of {1} enabled").format(enabled, total)
        self.model.refresh_all()
        self.set_guide_counts(guide_enabled, guide_total)

    def set_guide_counts(self, enabled: int, total: int) -> None:
        self._guide_counts = (enabled, total)
        self.set_property("guideEnabled", self.tr("Enabled: {0}").format(enabled))
        self.set_property("guideDisabled", self.tr("Disabled: {0}").format(total - enabled))

    def refresh_section_counts(self):
        self._refresh_counts()

    def set_force_solarium_fallback_visible(self, visible: bool):
        self._solarium_visible = visible
        self.model.set_filter(self._query, self._filter_mode)
        self._refresh_counts()

    def _retheme(self):
        try:
            self._icon_version += 1
            self.set_property("iconVersion", self._icon_version)
            self.apply_theme()
        except RuntimeError:
            pass

    def _sync_whole_card_toggle(self):
        enabled = False
        try:
            enabled = bool(
                self.window.settings.value("tweak_click_anywhere", False, type=bool))
        except Exception:
            enabled = False
        self.set_whole_card_toggle(enabled)

    def set_whole_card_toggle(self, enabled: bool) -> None:
        self.model._set_whole_card_toggle(bool(enabled))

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