from enum import Enum
from typing import Any, Optional

from src.controllers.archive_safety import package_matches
from src.controllers.plist_handler import write_plist_value
from src.controllers.xml_handler import set_xml_value, set_xml_values
from src.utils.color import RgbColor

from . import TemplateOption


class SetterType(Enum):
    textbox = "textbox"
    slider = "slider"
    toggle = "toggle"
    color_picker = "color_picker"


class SetOption(TemplateOption):
    identifier: str
    key: str
    setter_type: SetterType
    use_ca_id: bool = False
    min_value: Optional[int] = None
    max_value: Optional[int] = None
    step: int = 1
    value_type = int
    inverted: bool = False
    toggle_off_value: Optional[Any] = None
    toggle_on_value: Optional[Any] = None
    sets_opacity: bool = False
    value: Any = 0
    value_tag: Optional[str] = None

    def split_value(self, value):
        if value == None:
            return None
        if isinstance(value, str) and ' ' in value:
            rm = value
            if '(' in value and ')' in value:
                rm = value.split('(')
                self.value_tag = rm[0]
                rm = rm[1].removesuffix(')')
            parsed_spl = list(map(self.convert_str, rm.split(' ')))
            if self.setter_type == SetterType.color_picker:
                alpha = 255
                if len(parsed_spl) >= 4:
                    self.sets_opacity = True
                    alpha = self.convert_color(parsed_spl[3])
                return RgbColor(self.convert_color(parsed_spl[0]), self.convert_color(parsed_spl[1]),
                                self.convert_color(parsed_spl[2]), alpha)
            return parsed_spl
        return value

    def __init__(self, data: dict):
        super().__init__(data=data)
        self.identifier = data['identifier']
        self.key = data['key']
        self.setter_type = SetterType[data['setter_type']]
        if 'use_ca_id' in data:
            self.use_ca_id = data['use_ca_id']
        if 'value_type' in data:
            self.value_type = data['value_type']
        if self.setter_type == SetterType.slider:
            self.min_value, self.max_value = data['min_value'], data['max_value']
        elif self.setter_type == SetterType.textbox:
            if 'min_value' in data:
                self.min_value = data['min_value']
            if 'max_value' in data:
                self.max_value = data['max_value']
        for key in ('step', 'inverted', 'toggle_off_value', 'toggle_on_value', 'sets_opacity'):
            if key in data:
                setattr(self, key, data[key])
        if 'default_value' in data:
            self.value = data['default_value']
        elif self.setter_type == SetterType.toggle:
            self.value = False
        elif self.min_value != None:
            self.value = self.min_value
        elif self.max_value != None:
            self.value = self.max_value
        self.min_value = self.split_value(self.min_value)
        self.max_value = self.split_value(self.max_value)
        self.step = self.split_value(self.step)
        self.value = self.split_value(self.value)

    def correct_slider_pos(self, pos: int, index: int = 0):
        # snap to a divisible step value
        step = self.convert_float(self.step)
        if isinstance(step, list):
            step = step[index]
        if pos % step != 0:
            min_val = self.convert_float(self.min_value)
            max_val = self.convert_float(self.max_value)
            if isinstance(min_val, list):
                min_val, max_val = min_val[index], max_val[index]
            if pos % step < step / 2:
                pos = pos - (pos % step)
            else:
                pos = pos + (step - (pos % step))
            if pos < min_val:
                pos = min_val
            elif pos > max_val:
                pos = max_val
        return pos

    def convert_float(self, value: float) -> int:
        if self.value_type != "float":
            return value
        if isinstance(value, list):
            return [self.convert_float(item) for item in value]
        return int(value * 1000)

    def convert_str(self, value: str):
        if self.value_type == "float":
            return float(value)
        if isinstance(value, int) or (isinstance(value, str) and value.isdigit() and '.' not in value):
            return int(value)
        if self.setter_type == SetterType.slider:
            self.value_type = "float"
        return float(value)

    def convert_color(self, value: float):
        return round(min(1, value) * 255)

    def convert_back(self, value):
        if isinstance(value, RgbColor):
            back_list = [str(value.redF()), str(value.greenF()), str(value.blueF())]
        elif not isinstance(value, list):
            return value
        else:
            back_list = [str(item) for item in value]
        back_str = ' '.join(back_list)
        return back_str if self.value_tag is None else self.value_tag + "(" + back_str + ")"

    def update_value(self, nv: int, index: int = None):
        if self.setter_type == SetterType.slider:
            nv = self.correct_slider_pos(nv, index)
            if self.value_type == "float":
                nv = float(nv) / 1000.0
        if isinstance(self.value, list):
            self.value[index] = nv
        else:
            self.value = nv

    def update_bool(self, nv: bool):
        self.value = nv

    def update_color(self, color: RgbColor):
        self.value = color

    def apply(self, container_path: str):
        apply_val = self.value
        if self.setter_type == SetterType.toggle:
            if self.inverted:
                apply_val = not apply_val
            if apply_val and self.toggle_on_value != None:
                apply_val = self.toggle_on_value
            elif not apply_val and self.toggle_off_value != None:
                apply_val = self.toggle_off_value
        for file in self.files:
            for full_path in package_matches(container_path, file):
                if full_path.endswith((".caml", ".xml")):
                    if self.sets_opacity and isinstance(self.value, RgbColor):
                        set_xml_values(file=full_path, id=self.identifier, keys=[self.key, "opacity"],
                                       values=[self.convert_back(apply_val), str(self.value.alphaF())],
                                       use_ca_id=self.use_ca_id)
                    else:
                        set_xml_value(file=full_path, id=self.identifier, key=self.key,
                                      val=self.convert_back(apply_val), use_ca_id=self.use_ca_id)
                elif full_path.endswith(".plist"):
                    write_plist_value(full_path, self.key, apply_val)
                else:
                    with open(full_path, "r") as in_file:
                        contents = in_file.read()
                    with open(full_path, "w") as out_file:
                        out_file.write(contents.replace(self.key, str(apply_val)))
