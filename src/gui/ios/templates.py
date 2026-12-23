"""Community Tweaks (Templates) page.

The page content is drawn by QML (``src/gui/qml/template_list.qml``) from a
:class:`TemplateListModel`; this module owns every behavior: importing
``.batter`` files, deleting templates, option values, preview visibility and
community tweak state. The QML controller in
``src/gui/ios/templates_qml.py`` only forwards the row actions back here.
"""


from __future__ import annotations

from PySide6.QtCore import Property, QCoreApplication, QObject, QUrl, Signal, Slot
from PySide6.QtGui import QColor, QDesktopServices
from PySide6.QtWidgets import (
    QFileDialog,
    QMessageBox,
    QVBoxLayout,
    QWidget,
)

from src.gui.ios.templates_model import (
    ACTION,
    BANNER,
    BUILDER,
    COLOR,
    COMBO,
    FILE,
    MULTI,
    NOTE,
    PLACEHOLDER,
    PREVIEWS,
    SECTION,
    SLIDER,
    SWITCH,
    TEMPLATE,
    TEXTFIELD,
    TWEAK,
    TemplateListModel,
    TemplateRow,
)
from src.gui.ios.templates_qml import TemplateListView, TemplatesController
from src.gui.qml_support import QmlWindow
from src.gui.theme import ColorThemeManager
from src.gui.theme.theme_manager import connect_visible_theme
from src.tweaks.posterboard.community_tweaks import CommunityTweak
from src.tweaks.posterboard.template_file import TemplateFile
from src.tweaks.posterboard.template_options import (
    PickerOption,
    RemoveOption,
    ReplaceOption,
    SetOption,
)
from src.tweaks.posterboard.template_options.set_option import SetterType
from src.tweaks.tweaks import TweakID, tweaks
from src.utils.color import RgbColor

BATTER_BUILDER_URL = "https://github.com/GoldensHQ/templatebuild"


def _tr(text: str) -> str:
    return QCoreApplication.translate("Nugget", text)


def _to_qcolor(color: RgbColor) -> QColor:
    return QColor(color.red, color.green, color.blue, color.alpha)


def _from_qcolor(color: QColor) -> RgbColor:
    return RgbColor(color.red(), color.green(), color.blue(), color.alpha())


def _at(item, index: int):
    return item[index] if isinstance(item, list) else item


class _ColorController(QObject):
    """RGBA state of the colour picker dialog."""

    changed = Signal()

    def __init__(self, color: QColor, dialog: "_ColorPickerDialog",
                 parent=None):
        super().__init__(parent)
        self._dialog = dialog
        self._color = QColor(color)

    def color(self) -> QColor:
        return QColor(self._color)

    @Property(int, notify=changed)
    def red(self) -> int:
        return self._color.red()

    @Property(int, notify=changed)
    def green(self) -> int:
        return self._color.green()

    @Property(int, notify=changed)
    def blue(self) -> int:
        return self._color.blue()

    @Property(int, notify=changed)
    def alpha(self) -> int:
        return self._color.alpha()

    @Property(str, notify=changed)
    def hex(self) -> str:
        return self._color.name(QColor.NameFormat.HexArgb).upper()

    @Property(str, notify=changed)
    def preview(self) -> str:
        return self._color.name(QColor.NameFormat.HexArgb)

    def _set_channel(self, name: str, value: int) -> None:
        value = max(0, min(255, int(value)))
        if getattr(self._color, name)() == value:
            return
        getattr(self._color, "set" + name.capitalize())(value)
        self.changed.emit()

    @Slot(int)
    def setRed(self, value: int) -> None:
        self._set_channel("red", value)

    @Slot(int)
    def setGreen(self, value: int) -> None:
        self._set_channel("green", value)

    @Slot(int)
    def setBlue(self, value: int) -> None:
        self._set_channel("blue", value)

    @Slot(int)
    def setAlpha(self, value: int) -> None:
        self._set_channel("alpha", value)

    @Slot(str)
    def setHex(self, text: str) -> None:
        value = (text or "").strip()
        if not value:
            return
        if not value.startswith("#"):
            value = "#" + value
        candidate = QColor(value)
        if not candidate.isValid():
            return
        if len(value) == 7:  # no alpha typed: keep the current one
            candidate.setAlpha(self._color.alpha())
        if candidate == self._color:
            return
        self._color = candidate
        self.changed.emit()

    @Slot()
    def accept(self) -> None:
        self._dialog.accept()

    @Slot()
    def cancel(self) -> None:
        self._dialog.reject()


class _ColorPickerDialog(QmlWindow):
    """RGBA colour picker (the QML replacement of ``QColorDialog``)."""

    def __init__(self, color: QColor, parent=None, title: str = ""):
        title = title or _tr("Select Colour")
        self._controller = _ColorController(color, self)
        super().__init__(
            "templates_color_picker.qml",
            {
                "dialogController": self._controller,
                "headingText": title,
                "hexLabel": _tr("Hex"),
                "redLabel": _tr("Red"),
                "greenLabel": _tr("Green"),
                "blueLabel": _tr("Blue"),
                "alphaLabel": _tr("Alpha"),
                "cancelText": _tr("Cancel"),
                "confirmText": _tr("Select"),
            },
            parent=parent,
            title=title,
            size=(480, 400),
            clear_color="bg_primary",
        )
        self.setMinimumWidth(440)
        connect_visible_theme(self)

    def color(self) -> QColor:
        return self._controller.color()

    def _retheme(self) -> None:
        self.apply_theme()


class IOSTemplatesPage(TemplateListView):
    def __init__(self, window, parent=None):
        self.window = window
        # id(template) -> expanded; a template stays open until its chevron is
        # pressed, and a rebuilt page keeps that state.
        self._expanded: dict[int, bool] = {}

        self.model = TemplateListModel(self)
        self.controller = TemplatesController(self, self)
        super().__init__(self.model, self.controller, parent,
                         engine=window.ios_pages.qml_engine())
        self.view = self

        ColorThemeManager.instance().theme_changed.connect(self._retheme)
        self._retheme()
        self._load_templates_list()

    # ------------------------------------------------------------------
    # page shell
    # ------------------------------------------------------------------

    def _retheme(self):
        self.apply_theme()

    def open_batter_builder(self):
        QDesktopServices.openUrl(QUrl(BATTER_BUILDER_URL))

    def show_add_templates_dialog(self):
        selected_files, _ = QFileDialog.getOpenFileNames(
            self.window, _tr("Select Nugget Template Files"), "", "Zip Files (*.batter)"
        )
        if selected_files:
            templates_tweak = tweaks[TweakID.Templates]
            try:
                device_version = self.window.device_manager.get_current_device_version()
            except Exception:
                device_version = None
            for file in selected_files:
                try:
                    templates_tweak.add_template(file, device_version)
                except Exception as e:
                    QMessageBox.warning(
                        self.window, _tr("Import Failed"),
                        _tr("Failed to load template:\n{0}\n\n{1}").format(file, str(e)))
            self._load_templates_list()

    # ------------------------------------------------------------------
    # rows
    # ------------------------------------------------------------------

    def _templates(self) -> list[TemplateFile]:
        return tweaks[TweakID.Templates].templates

    def _is_expanded(self, template: TemplateFile) -> bool:
        return self._expanded.get(id(template), True)

    def _load_templates_list(self):
        self.model.set_rows(self._build_rows())

    def _build_rows(self) -> list[TemplateRow]:
        rows: list[TemplateRow] = [
            TemplateRow(ACTION, key="import",
                        title=_tr("Import Templates (.batter)")),
            TemplateRow(
                BUILDER, key="builder",
                title=_tr("Create Your Own Template"),
                subtitle=_tr("TemplateBuild makes switches, sliders and lists "
                             "without writing JSON")),
        ]
        templates = self._templates()
        if not templates:
            rows.append(TemplateRow(PLACEHOLDER, key="empty",
                                    title=_tr("No templates added yet")))
        try:
            device_version = self.window.device_manager.get_current_device_version()
        except Exception:
            device_version = None
        for index, template in enumerate(templates):
            key = f"t{index}"
            expanded = self._is_expanded(template)
            rows.append(TemplateRow(
                TEMPLATE, key=key, title=template.name,
                subtitle=f"by {template.author}" if template.author else "",
                value=template.domain or "", expanded=expanded,
                payload=template))
            if expanded:
                rows.extend(self._template_rows(key, template, device_version))
        return rows

    def _template_rows(self, template_key: str, template: TemplateFile,
                       device_version) -> list[TemplateRow]:
        rows: list[TemplateRow] = []
        if template.previews:
            images, visible = self._preview_state(template)
            rows.append(TemplateRow(
                PREVIEWS, key=f"{template_key}:previews", owner=template_key,
                images=images, items=visible, layout=template.preview_layout))
        if template.banner_text:
            rows.append(TemplateRow(
                BANNER, key=f"{template_key}:banner", owner=template_key,
                title=template.banner_text))
        if template.description:
            rows.append(TemplateRow(
                NOTE, key=f"{template_key}:desc", owner=template_key,
                title=template.description))
        if template.change_bundle_id:
            rows.append(TemplateRow(
                TEXTFIELD, key=f"{template_key}:bundle", owner=template_key,
                title=_tr("App bundle id:"),
                subtitle=_tr("Bundle id (default: {0})").format(
                    template.domain.removeprefix("AppDomain-")),
                value=template.bundle_id or "", payload=template))
        for option_index, option in enumerate(template.options):
            rows.extend(self._option_rows(template_key, option_index, option))
        if template.tweaks:
            rows.append(TemplateRow(
                SECTION, key=f"{template_key}:tweaks", owner=template_key,
                title=_tr("Tweaks")))
            for tweak_index, tweak in enumerate(template.tweaks):
                rows.extend(self._tweak_rows(
                    template_key, tweak_index, tweak, device_version))
        return rows

    def _option_rows(self, template_key: str, option_index: int,
                     option) -> list[TemplateRow]:
        key = f"{template_key}:o{option_index}"
        rows: list[TemplateRow] = []
        if isinstance(option, ReplaceOption):
            label = ("* " if option.required else "") + option.label
            rows.append(TemplateRow(
                FILE, key=key, owner=template_key, title=label,
                subtitle=option.button_label, value=option.value or "",
                checked=option.value is not None,
                items=[option.button_label, _tr("Remove Selected File")],
                payload=option))
        elif isinstance(option, RemoveOption):
            rows.append(TemplateRow(
                SWITCH, key=key, owner=template_key, title=option.label,
                checked=bool(option.value), payload=option))
        elif isinstance(option, SetOption):
            rows.extend(self._set_option_rows(key, template_key, option))
        elif isinstance(option, PickerOption):
            labels = [element.label for element in option.options]
            if option.allow_multiple_selection:
                selected = list(option.selection)
                rows.append(TemplateRow(
                    MULTI, key=key, owner=template_key, title=option.label,
                    options=labels,
                    items=[label in selected for label in labels],
                    payload=option))
            else:
                selected = int(option.selection)
                rows.append(TemplateRow(
                    COMBO, key=key, owner=template_key, title=option.label,
                    options=labels, selected=selected,
                    value=labels[selected] if 0 <= selected < len(labels) else "",
                    payload=option))
        return rows

    def _set_option_rows(self, key: str, template_key: str,
                         option: SetOption) -> list[TemplateRow]:
        rows: list[TemplateRow] = []
        if option.setter_type == SetterType.toggle:
            rows.append(TemplateRow(
                SWITCH, key=key, owner=template_key, title=option.label,
                checked=bool(option.value), payload=option))
        elif option.setter_type == SetterType.textbox:
            rows.append(TemplateRow(
                TEXTFIELD, key=key, owner=template_key, title=option.label,
                subtitle=_tr("Value"),
                value=str(option.convert_back(option.value)), payload=option))
        elif option.setter_type == SetterType.slider:
            is_list = isinstance(option.value, list)
            values = option.value if is_list else [option.value]
            for index, current in enumerate(values):
                rows.append(TemplateRow(
                    SLIDER, key=f"{key}:{index}", owner=template_key,
                    title=option.label,
                    value=option.convert_float(current),
                    minimum=option.convert_float(_at(option.min_value, index)),
                    maximum=option.convert_float(_at(option.max_value, index)),
                    step=option.convert_float(_at(option.step, index)),
                    selected=index if is_list else -1,
                    format="float" if option.value_type == "float" else "int",
                    payload=(option, index if is_list else None)))
        elif option.setter_type == SetterType.color_picker:
            color = option.value
            rows.append(TemplateRow(
                COLOR, key=key, owner=template_key, title=option.label,
                value=color.name(), items=[color.alpha], payload=option))
        return rows

    def _tweak_rows(self, template_key: str, tweak_index: int,
                    tweak: CommunityTweak, device_version) -> list[TemplateRow]:
        key = f"{template_key}:w{tweak_index}"
        notes = []
        if tweak.description:
            notes.append(tweak.description)
        if not tweak.supports(device_version):
            notes.append(_tr("Not applied on iOS {0}.").format(device_version))
        notes.append(_tr("Writes: {0}").format(", ".join(tweak.paths())))
        rows = [TemplateRow(
            TWEAK, key=key, owner=template_key, title=tweak.label,
            subtitle="\n".join(notes), checked=bool(tweak.enabled),
            payload=tweak)]
        control = tweak.control
        if control is not None:
            control_key = key + ":ctl"
            rows.append(self._tweak_control_row(
                control_key, template_key, tweak, control))
        return rows

    def _tweak_control_row(self, key: str, template_key: str,
                           tweak: CommunityTweak, control) -> TemplateRow:
        enabled = bool(tweak.enabled)
        if control.type == "text":
            return TemplateRow(
                TEXTFIELD, key=key, owner=template_key, enabled=enabled,
                value=tweak.value or "", max_length=control.max_length,
                indent=16, payload=tweak)
        if control.type == "choice":
            labels = [label for label, _ in control.choices]
            values = [value for _, value in control.choices]
            selected = values.index(tweak.value) if tweak.value in values else 0
            return TemplateRow(
                COMBO, key=key, owner=template_key, enabled=enabled,
                options=labels, selected=selected,
                value=labels[selected] if labels else "",
                indent=16, payload=tweak)
        return TemplateRow(
            SLIDER, key=key, owner=template_key, enabled=enabled,
            value=tweak.value if isinstance(tweak.value, (int, float)) else control.min,
            minimum=control.min, maximum=control.max, step=control.step,
            format="value", indent=16, payload=tweak)

    # ------------------------------------------------------------------
    # previews
    # ------------------------------------------------------------------

    def _preview_state(self, template: TemplateFile) -> tuple[list, list]:
        """Image URLs and per-image visibility for the template's previews.

        Applies the same rules the old widget editor applied one preview
        label at a time: a replace option swaps the artwork, a remove option
        hides it, a picker shows only the chosen elements.
        """
        state = {path: {"source": source, "visible": True}
                 for path, source in template.previews.items()}
        for option in template.options:
            associated = option.associated_preview
            if isinstance(option, ReplaceOption):
                if associated in state and option.value:
                    state[associated]["source"] = option.value
            elif isinstance(option, RemoveOption):
                if associated in state:
                    state[associated]["visible"] = not option.is_hidden()
            elif isinstance(option, PickerOption):
                for index, element in enumerate(option.options):
                    if element.associated_preview not in state:
                        continue
                    if option.allow_multiple_selection:
                        visible = element.label in option.selection
                    else:
                        visible = option.selection == index
                    state[element.associated_preview]["visible"] = visible
        images = [QUrl.fromLocalFile(item["source"]).toString()
                  for item in state.values()]
        visible = [item["visible"] for item in state.values()]
        return images, visible

    def _refresh_previews(self, template_key: str):
        if not template_key:
            return
        template_row = self.model.row_for_key(template_key)
        preview_row = self.model.row_for_key(template_key + ":previews")
        if template_row is None or preview_row is None:
            return
        images, visible = self._preview_state(template_row.payload)
        preview_row.images = images
        preview_row.items = visible
        self.model.refresh_row(preview_row)

    # ------------------------------------------------------------------
    # actions coming from QML
    # ------------------------------------------------------------------

    def _activate_row(self, key: str):
        if key == "import":
            self.show_add_templates_dialog()
        elif key == "builder":
            self.open_batter_builder()

    def _toggle_template(self, key: str):
        row = self.model.row_for_key(key)
        if row is None or not isinstance(row.payload, TemplateFile):
            return
        self._expanded[id(row.payload)] = not row.expanded
        self._load_templates_list()

    def _remove_template(self, key: str):
        row = self.model.row_for_key(key)
        if row is None or not isinstance(row.payload, TemplateFile):
            return
        template = row.payload
        container = tweaks[TweakID.Templates]
        if template in container.templates:
            container.templates.remove(template)
        template.clean_files()
        self._expanded.pop(id(template), None)
        self._load_templates_list()

    def _switch_toggled(self, key: str, checked: bool):
        row = self.model.row_for_key(key)
        if row is None:
            return
        payload = row.payload
        if isinstance(payload, CommunityTweak):
            payload.enabled = bool(checked)
            control = self.model.row_for_key(key + ":ctl")
            if control is not None:
                control.enabled = bool(checked)
                self.model.refresh_row(control)
            row.checked = bool(checked)
            self.model.refresh_row(row)
            return
        if isinstance(payload, RemoveOption):
            payload.set_option(bool(checked))
        elif isinstance(payload, SetOption):
            payload.update_bool(bool(checked))
        row.checked = bool(checked)
        self.model.refresh_row(row)
        self._refresh_previews(row.owner)

    def _text_changed(self, key: str, text: str):
        row = self.model.row_for_key(key)
        if row is None:
            return
        payload = row.payload
        if isinstance(payload, CommunityTweak):
            if payload.control is not None:
                payload.value = payload.control.clamp(text)
        elif isinstance(payload, SetOption):
            payload.update_value(text)
        elif isinstance(payload, TemplateFile):
            payload.update_bundle_id(text)
            header = self.model.row_for_key(row.owner)
            if header is not None:
                header.value = f"AppDomain-{text}"
                self.model.refresh_row(header)

    def _combo_selected(self, key: str, index: int):
        row = self.model.row_for_key(key)
        if row is None:
            return
        payload = row.payload
        if isinstance(payload, CommunityTweak):
            control = payload.control
            if control is not None and 0 <= index < len(control.choices):
                payload.value = control.choices[index][1]
            return
        if isinstance(payload, PickerOption) and 0 <= index < len(payload.options):
            payload.onPickerUpdate(index)
            row.selected = index
            row.value = payload.options[index].label
            self.model.refresh_row(row)
            self._refresh_previews(row.owner)

    def _multi_toggled(self, key: str, index: int):
        row = self.model.row_for_key(key)
        if row is None:
            return
        payload = row.payload
        if not isinstance(payload, PickerOption) or not 0 <= index < len(payload.options):
            return
        label = payload.options[index].label
        selection = list(payload.selection)
        if label in selection:
            selection.remove(label)
        else:
            selection.append(label)
        payload.onPickerUpdate(selection)
        row.items = [element.label in selection for element in payload.options]
        self.model.refresh_row(row)
        self._refresh_previews(row.owner)

    def _slider_moved(self, key: str, index: int, value: float):
        row = self.model.row_for_key(key)
        if row is None:
            return
        payload = row.payload
        if isinstance(payload, CommunityTweak):
            if payload.control is not None:
                payload.value = payload.control.clamp(float(value))
        elif isinstance(payload, tuple) and payload and isinstance(payload[0], SetOption):
            option, option_index = payload
            option.update_value(value, option_index)

    def _color_picked(self, key: str):
        row = self.model.row_for_key(key)
        if row is None or not isinstance(row.payload, SetOption):
            return
        option = row.payload
        dialog = _ColorPickerDialog(
            _to_qcolor(option.value), self.window, _tr("Select Colour"))
        accepted = dialog.exec() == 1
        color = dialog.color()
        dialog.deleteLater()
        if not accepted or not color.isValid():
            return
        option.update_color(_from_qcolor(color))
        row.value = option.value.name()
        row.items = [option.value.alpha]
        self.model.refresh_row(row)

    def _file_picked(self, key: str):
        row = self.model.row_for_key(key)
        if row is None or not isinstance(row.payload, ReplaceOption):
            return
        option = row.payload
        if option.value is None:
            selected, _ = QFileDialog.getOpenFileName(
                self.window, _tr("Select File"), "", option.allowed_files,
                options=QFileDialog.Option.ReadOnly)
            if not selected:
                return
            option.value = selected
        else:
            option.value = None
        row.value = option.value or ""
        row.checked = option.value is not None
        self.model.refresh_row(row)
        self._refresh_previews(row.owner)