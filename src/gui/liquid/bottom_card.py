"""Bottom card controller — QML card sliding up from the window's bottom edge.

Mounted as an overlay on the page stack root (same pattern as the dock), so it
paints above every page on every platform without widget stacking hacks.
"""

import re

from PySide6.QtCore import (
    QCoreApplication,
    QEventLoop,
    QMetaObject,
    QRegularExpression,
    Qt,
    Slot,
)
from PySide6.QtGui import QColor

from src.gui.qml_support import QmlPage


def _tr(text: str) -> str:
    return QCoreApplication.translate("Nugget", text)


def _decimals_for_step(step) -> int:
    try:
        text = f"{float(step):.6f}".rstrip("0")
    except (TypeError, ValueError):
        return 0
    if text.endswith("."):
        return 0
    return len(text.split(".", 1)[1])


class BottomCard(QmlPage):
    """QML bottom card, mounted above the page stack.

    Call :meth:`show_card` to slide it up, :meth:`hide_card` to slide it down.
    Fill the card through ``title`` / ``placeholder``; the QML side owns layout
    and animation, the Python side owns lifecycle. Optional ``buttons`` (a list
    of ``{"label": str}`` maps, optionally ``"danger": True`` or
    ``"primary": True``) are drawn in a row at the bottom; the chosen index
    goes to ``on_choice``.

    The blocking helpers :meth:`ask`, :meth:`prompt`, :meth:`choose`,
    :meth:`pick_color` and :meth:`show_progress` let code that used to open a
    modal dialog use the card instead.
    """

    def __init__(self, engine, parent=None):
        super().__init__(engine, "bottom_card.qml", parent=parent)
        self.item.setProperty("isOpen", False)
        self.item.setProperty("buttons", [])
        self.item.setProperty("closable", True)
        self.item.setProperty("confirmEnabled", True)
        self.item.setProperty("inputVisible", False)
        self.item.setProperty("inputPassword", False)
        self.item.setProperty("inputText", "")
        self.item.setProperty("inputPlaceholder", "")
        self.item.setProperty("inputHint", "")
        self.item.setProperty("inputMaxLength", 0)
        self.item.setProperty("choiceVisible", False)
        self.item.setProperty("choiceRows", [])
        self.item.setProperty("choiceSearchable", False)
        self.item.setProperty("choiceSearchPlaceholder", "")
        self.item.setProperty("choiceQuery", "")
        self.item.setProperty("colorVisible", False)
        self.item.setProperty("colorR", 255)
        self.item.setProperty("colorG", 255)
        self.item.setProperty("colorB", 255)
        self.item.setProperty("colorA", 255)
        self.item.setProperty("colorHex", "#FFFFFFFF")
        self.item.setProperty("colorPreview", "#ffffffff")
        self.item.setProperty("colorError", "")
        self.item.setProperty("colorClearVisible", False)
        self.item.setProperty("visible", False)
        # Wire the QML signals so Python knows when hiding ends.
        self.item.dismissed.connect(self._on_dismissed)
        self.item.choiceClicked.connect(self._on_choice_clicked)
        self.item.closeRequested.connect(self._on_close_requested)
        self.item.inputEdited.connect(self._on_input_edited)
        self.item.choiceSearchEdited.connect(self._on_choice_search)
        self.item.choicePicked.connect(self._on_choice_picked)
        self.item.colorChannelEdited.connect(self._on_color_channel)
        self.item.colorHexEdited.connect(self._on_color_hex)
        self.item.colorClearRequested.connect(self._on_color_clear)
        self._visible = False
        self._on_choice = None
        self._loop = None
        self._modal_result = -1
        self._input_spec: dict = {}
        self._input_value = None
        self._choice_options: list[tuple[str, object]] = []
        self._choice_selected_index: int | None = None
        self._choice_query = ""
        self._color = QColor("#FFFFFF")
        self._color_cleared = False
        self._content_item = None
        self._content_close_callback = None
        self._content_destroy_on_close = True

    # ---- public API -------------------------------------------------------

    def show_content(self, title: str, item, on_close=None,
                     destroy_on_close: bool = True) -> None:
        """Show an arbitrary QML item filling the card body.

        The card keeps its header (title and Close button). ``on_close`` runs
        after the hide animation, once the item has been detached. Unless
        ``destroy_on_close`` is False the item is deleted with ``deleteLater``;
        pass False for a persistent view that is mounted again later.
        """
        self._clear_content()
        self.show_card(title=title, placeholder="", buttons=[], closable=True)
        self._content_item = item
        self._content_close_callback = on_close
        self._content_destroy_on_close = bool(destroy_on_close)
        self.item.setProperty("contentItem", item)

    def show_content_modal(self, title: str, item) -> int:
        """Show custom QML content in the card and block until dismissed.

        The content item is expected to emit a ``done(int)`` signal when the
        user confirms, cancels, or closes it; the emitted value is returned.
        Returns -1 when the card is closed without a result (Close button /
        Escape).
        """
        self._clear_content()
        loop = QEventLoop(self)
        self._loop = loop
        self._modal_result = -1
        try:
            item.done.connect(self.content_done)
        except (TypeError, RuntimeError):
            pass
        self.show_card(title=title, placeholder="", buttons=[], closable=True)
        self._content_item = item
        self._content_close_callback = None
        self._content_destroy_on_close = False
        self.item.setProperty("contentItem", item)
        if self._loop is loop:
            loop.exec()
        self._loop = None
        try:
            item.done.disconnect(self.content_done)
        except (TypeError, RuntimeError):
            pass
        return self._modal_result

    def show_card(self, title: str = "", placeholder: str = "",
                  buttons=None, on_choice=None, closable: bool = True) -> None:
        """Slide the card up from the bottom edge."""
        self._clear_content()
        self._on_choice = on_choice
        self.item.setProperty("visible", True)
        self.item.setProperty("title", title)
        self.item.setProperty("placeholder", placeholder)
        self.item.setProperty("buttons", list(buttons or []))
        self.item.setProperty("closable", bool(closable))
        self.item.setProperty("confirmEnabled", True)
        self.item.setProperty("inputVisible", False)
        self.item.setProperty("inputPassword", False)
        self.item.setProperty("inputText", "")
        self.item.setProperty("inputPlaceholder", "")
        self.item.setProperty("inputHint", "")
        self.item.setProperty("inputMaxLength", 0)
        self.item.setProperty("choiceVisible", False)
        self.item.setProperty("choiceRows", [])
        self.item.setProperty("choiceSearchable", False)
        self.item.setProperty("choiceSearchPlaceholder", "")
        self.item.setProperty("choiceQuery", "")
        self.item.setProperty("colorVisible", False)
        self.item.setProperty("colorError", "")
        self.item.setProperty("colorClearVisible", False)
        self._input_spec = {}
        self._input_value = None
        self._choice_options = []
        self._choice_selected_index = None
        self._choice_query = ""
        self._color_cleared = False
        self.item.setProperty("isOpen", True)
        self._visible = True
        self.item.setZ(30)  # above the dock (z=10) and the test menu (z=20)

    def show_progress(self, title: str, text: str = "") -> None:
        """Open a non-dismissible card whose text can be updated."""
        self.show_card(title=title, placeholder=text, buttons=[], closable=False)

    def set_placeholder(self, text: str) -> None:
        self.item.setProperty("placeholder", text)

    def hide_card(self) -> None:
        """Slide the card down and hide it once the animation ends."""
        if not self._visible:
            return
        self.item.setProperty("isOpen", False)
        self._on_choice = None

    def is_visible(self) -> bool:
        return self._visible

    def is_open(self) -> bool:
        return bool(self.item.property("isOpen"))

    def content_item(self):
        return self._content_item

    # ---- blocking helpers ------------------------------------------------

    def ask(self, title: str, text: str = "", buttons=None,
            closable: bool = True) -> int:
        """Show the card and wait for a button; return its index or -1."""
        loop = QEventLoop(self)
        self._loop = loop
        self._modal_result = -1
        self.show_card(
            title=title,
            placeholder=text,
            buttons=buttons or [{"label": _tr("OK")}],
            closable=closable,
        )
        if self._loop is loop:
            loop.exec()
        self._loop = None
        return self._modal_result

    def prompt(self, title: str, text: str = "", *,
               password: bool = False, initial: str = "",
               placeholder: str = "", pattern: str | None = None,
               number=None, step: float = 1.0, hint: str = "",
               max_length: int = 0, confirm_text: str | None = None,
               cancel_text: str | None = None) -> tuple[object, bool]:
        """Show the card with a text field; return (value, confirmed).

        ``number`` is ``(minimum, maximum)`` for a numeric field; the value is
        then an int (for an integral ``step``) or a float rounded to the step's
        decimals. ``pattern`` validates text with a regular expression. The
        confirm button stays disabled while the value is invalid.
        """
        loop = QEventLoop(self)
        self._loop = loop
        self._modal_result = -1
        self.show_card(
            title=title,
            placeholder=text,
            buttons=[
                {"label": confirm_text or _tr("OK"), "primary": True},
                {"label": cancel_text or _tr("Cancel")},
            ],
            closable=True,
        )
        self._input_spec = {
            "pattern": pattern,
            "number": ((float(number[0]), float(number[1]), float(step))
                       if number is not None else None),
            "max_length": int(max_length or 0),
        }
        initial_text = "" if initial is None else str(initial)
        self.item.setProperty("inputPlaceholder", placeholder or "")
        self.item.setProperty("inputHint", hint or "")
        self.item.setProperty("inputMaxLength", int(max_length or 0))
        self.item.setProperty("inputPassword", bool(password))
        self.item.setProperty("inputText", initial_text)
        self._validate_input(initial_text)
        self.item.setProperty("inputVisible", True)
        if self._loop is loop:
            loop.exec()
        self._loop = None
        self.item.setProperty("inputVisible", False)
        ok = self._modal_result == 0
        if not ok:
            value = None if self._input_spec.get("number") is not None else ""
            return value, False
        value = self._input_value
        if value is None:
            return ("" if self._input_spec.get("number") is None else 0), False
        return value, True

    def choose(self, title: str, text: str = "", options=None, current=None, *,
               searchable: bool = False, search_placeholder: str = "",
               confirm_text: str | None = None,
               cancel_text: str | None = None) -> tuple[object, bool]:
        """Show the card with a selectable list; return (value, confirmed).

        ``options`` is a list of ``(label, value)`` pairs. ``current`` picks the
        initially selected value (``None`` selects nothing).
        """
        loop = QEventLoop(self)
        self._loop = loop
        self._modal_result = -1
        self.show_card(
            title=title,
            placeholder=text,
            buttons=[
                {"label": confirm_text or _tr("OK"), "primary": True},
                {"label": cancel_text or _tr("Cancel")},
            ],
            closable=True,
        )
        self._choice_options = [
            (str(label), value) for label, value in (options or ())]
        self._choice_selected_index = None
        for index, (_label, value) in enumerate(self._choice_options):
            if current is not None and type(value) is type(current) and value == current:
                self._choice_selected_index = index
                break
        self._choice_query = ""
        self.item.setProperty("choiceQuery", "")
        self.item.setProperty("choiceSearchable", bool(searchable))
        self.item.setProperty(
            "choiceSearchPlaceholder", search_placeholder or _tr("Search options"))
        self._refresh_choice_rows()
        self.item.setProperty("choiceVisible", True)
        if self._loop is loop:
            loop.exec()
        self._loop = None
        self.item.setProperty("choiceVisible", False)
        ok = self._modal_result == 0
        index = self._choice_selected_index
        if (not ok or index is None
                or not (0 <= index < len(self._choice_options))):
            return None, False
        return self._choice_options[index][1], True

    def pick_color(self, title: str, text: str = "", color=None, *,
                   clearable: bool = False, confirm_text: str | None = None,
                   cancel_text: str | None = None) -> tuple[QColor | None, bool]:
        """Show the RGBA colour editor; return (color, confirmed).

        A confirmed ``None`` colour means the user pressed Clear (only shown
        when ``clearable`` is true).
        """
        loop = QEventLoop(self)
        self._loop = loop
        self._modal_result = -1
        self.show_card(
            title=title,
            placeholder=text,
            buttons=[
                {"label": confirm_text or _tr("OK"), "primary": True},
                {"label": cancel_text or _tr("Cancel")},
            ],
            closable=True,
        )
        candidate = QColor(color) if color is not None else QColor("#FFFFFF")
        self._color = candidate if candidate.isValid() else QColor("#FFFFFF")
        self._color_cleared = False
        self._push_color(clear_error=True)
        self.item.setProperty("colorClearVisible", bool(clearable))
        self.item.setProperty("colorVisible", True)
        if self._loop is loop:
            loop.exec()
        self._loop = None
        self.item.setProperty("colorVisible", False)
        ok = self._modal_result == 0
        if not ok:
            return None, False
        if self._color_cleared:
            return None, True
        return QColor(self._color), True

    # ---- input validation ------------------------------------------------

    def _validate_input(self, text: str) -> None:
        spec = self._input_spec or {}
        if not spec:
            return
        value = text
        valid = True
        max_length = spec.get("max_length") or 0
        if max_length and len(text) > max_length:
            valid = False
        pattern = spec.get("pattern")
        if valid and pattern and not QRegularExpression(pattern).match(text).hasMatch():
            valid = False
        number = spec.get("number")
        if valid and number is not None:
            minimum, maximum, step = number
            decimals = _decimals_for_step(step)
            stripped = text.strip()
            if decimals == 0:
                if not re.fullmatch(r"[+-]?\d+", stripped):
                    valid = False
                else:
                    parsed = int(stripped)
                    valid = minimum <= parsed <= maximum
                    value = parsed
            else:
                if not re.fullmatch(r"[+-]?(\d+(\.\d*)?|\.\d+)", stripped):
                    valid = False
                else:
                    parsed = round(float(stripped), decimals)
                    valid = minimum <= parsed <= maximum
                    value = parsed
        self._input_value = value if valid else None
        self.item.setProperty("confirmEnabled", bool(valid))

    @Slot(str)
    def _on_input_edited(self, text: str) -> None:
        if self._loop is None:
            return
        self._validate_input(text or "")

    # ---- choice list -----------------------------------------------------

    def _refresh_choice_rows(self) -> None:
        query = self._choice_query.casefold().strip()
        visible: list[int] = []
        for index, (label, _value) in enumerate(self._choice_options):
            if query and query not in label.casefold():
                continue
            visible.append(index)
        if (query and self._choice_selected_index not in visible
                and visible):
            self._choice_selected_index = visible[0]
        rows = []
        for index in visible:
            label, _value = self._choice_options[index]
            rows.append({
                "index": index,
                "label": label,
                "selected": index == self._choice_selected_index,
            })
        self.item.setProperty("choiceRows", rows)
        self.item.setProperty(
            "confirmEnabled",
            self._choice_selected_index is not None
            and self._choice_selected_index in visible)

    @Slot(str)
    def _on_choice_search(self, text: str) -> None:
        if self._loop is None:
            return
        self._choice_query = text or ""
        self._refresh_choice_rows()

    @Slot(int)
    def _on_choice_picked(self, index: int) -> None:
        if self._loop is None:
            return
        if not (0 <= index < len(self._choice_options)):
            return
        self._choice_selected_index = index
        self._refresh_choice_rows()

    # ---- colour editor ---------------------------------------------------

    def _push_color(self, clear_error: bool = False) -> None:
        color = self._color
        self.item.setProperty("colorR", int(color.red()))
        self.item.setProperty("colorG", int(color.green()))
        self.item.setProperty("colorB", int(color.blue()))
        self.item.setProperty("colorA", int(color.alpha()))
        self.item.setProperty("colorHex", color.name(QColor.NameFormat.HexArgb).upper())
        self.item.setProperty("colorPreview", color.name(QColor.NameFormat.HexArgb))
        if clear_error:
            self.item.setProperty("colorError", "")

    @Slot(int, int)
    def _on_color_channel(self, channel: int, value: int) -> None:
        if self._loop is None:
            return
        value = max(0, min(255, int(value)))
        if channel == 0:
            self._color.setRed(value)
        elif channel == 1:
            self._color.setGreen(value)
        elif channel == 2:
            self._color.setBlue(value)
        elif channel == 3:
            self._color.setAlpha(value)
        self._push_color(clear_error=True)

    @Slot(str)
    def _on_color_hex(self, text: str) -> None:
        raw = (text or "").strip()
        if raw and not raw.startswith("#"):
            raw = "#" + raw
        if re.fullmatch(r"#[0-9A-Fa-f]{6}", raw):
            candidate = QColor(raw)
            if candidate.isValid():
                candidate.setAlpha(self._color.alpha())
        elif re.fullmatch(r"#[0-9A-Fa-f]{8}", raw):
            candidate = QColor(raw)
        else:
            candidate = QColor()
        if not candidate.isValid():
            self.item.setProperty("colorError", _tr("Enter a color like #RRGGBB."))
            return
        self._color = candidate
        self._push_color(clear_error=True)

    @Slot()
    def _on_color_clear(self) -> None:
        self._color_cleared = True
        self.item.setProperty("isOpen", False)
        if self._loop is not None:
            self._modal_result = 0
            loop, self._loop = self._loop, None
            loop.quit()

    # ---- internal ---------------------------------------------------------

    @Slot()
    def _on_close_requested(self) -> None:
        self._on_choice = None
        if self._loop is not None:
            self._modal_result = -1
            loop, self._loop = self._loop, None
            loop.quit()

    @Slot(int)
    def content_done(self, result: int) -> None:
        """Called by embedded content when the user confirms/cancels/closes."""
        self._modal_result = int(result)
        if self._loop is not None:
            loop, self._loop = self._loop, None
            loop.quit()
        self.item.setProperty("isOpen", False)

    @Slot(int)
    def _on_choice_clicked(self, index: int) -> None:
        callback, self._on_choice = self._on_choice, None
        self.item.setProperty("isOpen", False)
        if self._loop is not None:
            self._modal_result = int(index)
            loop, self._loop = self._loop, None
            loop.quit()
            return
        if callback is not None:
            callback(int(index))

    def _clear_content(self) -> None:
        item = self._content_item
        callback = self._content_close_callback
        destroy = self._content_destroy_on_close
        self._content_item = None
        self._content_close_callback = None
        self._content_destroy_on_close = True

        # QObject.setProperty(..., None) reaches a QML var property as
        # undefined. Reset through QML so contentItem becomes a real null and
        # the card's visibility bindings return to the standard rows.
        try:
            QMetaObject.invokeMethod(self.item, "clearContentItem")
        except RuntimeError:
            pass

        if item is not None:
            try:
                item.setParentItem(None)
                if destroy:
                    item.deleteLater()
            except RuntimeError:
                pass
        if callback is not None:
            callback()

    def _on_dismissed(self) -> None:
        self._visible = False
        self._on_choice = None
        self._clear_content()
