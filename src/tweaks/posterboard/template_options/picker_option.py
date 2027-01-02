import os
from shutil import move, rmtree
from typing import Optional

from src.controllers.archive_safety import package_path, safe_member

from . import TemplateOption


class PickerElement:
    label: str
    files: list[str]
    associated_preview: Optional[str] = None

    def __init__(self, option_data: dict):
        self.files = option_data.get('files', [])
        self.label = option_data['label']
        if not isinstance(self.files, list) or any(
                not isinstance(name, str) or not safe_member(name) for name in self.files):
            raise ValueError('Unsafe picker file paths')
        if 'associated_preview' in option_data:
            self.associated_preview = option_data['associated_preview']


class PickerOption(TemplateOption):
    options: list[PickerElement]
    allow_multiple_selection: bool = False
    rename: bool = False
    names: list[str]
    selection: int | list[str]
    default_val: int | list[int]

    def __init__(self, data: dict):
        super().__init__(data=data)
        self.options, self.names = [], []
        for opt in data['options']:
            self.options.append(PickerElement(opt))
        self.allow_multiple_selection = data.get('allow_multiple_selection', False)
        if not self.allow_multiple_selection:
            self.selection = 0
            if 'rename' in data:
                self.rename = data['rename']
                if self.rename:
                    self.names = data['names']
                    if not isinstance(self.names, list) or any(
                            not isinstance(name, str) or not safe_member(name) for name in self.names):
                        raise ValueError('Unsafe picker destination paths')
                    # an option may carry fewer files (e.g. a "None" choice)
                    if any(len(opt.files) > len(self.names) for opt in self.options):
                        raise ValueError('Picker rename needs a name for each option’s files')
        self.default_val = data.get('default_value', data.get(
            'default_values', [] if self.allow_multiple_selection else 0))
        indices = self.default_val if self.allow_multiple_selection else [self.default_val]
        if not isinstance(indices, list) or any(
                type(index) is not int or not 0 <= index < len(self.options)
                for index in indices):
            raise ValueError('Picker defaults must reference existing options')
        self.selection = ([self.options[index].label for index in indices]
                          if self.allow_multiple_selection else self.default_val)

    def onPickerUpdate(self, selection):
        self.selection = selection

    def apply(self, container_path: str):
        if self.allow_multiple_selection:
            sel_options = [opt for opt in self.options if opt.label in self.selection]
        else:
            sel_options = [self.options[self.selection]]
        for opt in self.options:
            if opt not in sel_options:
                for file in opt.files:
                    path = package_path(container_path, file)
                    if os.path.isdir(path):
                        rmtree(path=path, ignore_errors=True)
                    elif os.path.exists(path):
                        os.remove(path=path)
        if self.rename:
            for i in range(len(self.options[self.selection].files)):
                old_path = package_path(container_path, self.options[self.selection].files[i])
                new_path = package_path(container_path, self.names[i])
                if os.path.isdir(old_path):
                    move(old_path, new_path)
                else:
                    os.rename(old_path, new_path)
