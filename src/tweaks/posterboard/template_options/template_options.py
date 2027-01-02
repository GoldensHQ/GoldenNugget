"""
template option model (Qt-free).
It's there because the option classes hold data and know how to apply it to a template container;
rendering lives in src.gui.ios.templates.
"""
from enum import Enum
from typing import Optional

from src.controllers.archive_safety import safe_member


class OptionType(Enum):
    replace = "replace"
    remove = "remove"
    set = "set"
    picker = "picker"
    bundle_id = "bundle_id"


class TemplateOption:
    type: OptionType
    label: str
    files: list[str]
    associated_preview: Optional[str]

    def __init__(self, data: dict):
        self.type = OptionType[data['type']]
        self.label = data['label']
        if self.type == OptionType.picker:
            self.files = []
        else:
            self.files = data['files']
            if not isinstance(self.files, list) or any(
                    not isinstance(name, str) or not safe_member(name) for name in self.files):
                raise ValueError('Unsafe template file paths')
        self.associated_preview = data.get('associated_preview')

    def apply(self, container_path: str):
        raise NotImplementedError
