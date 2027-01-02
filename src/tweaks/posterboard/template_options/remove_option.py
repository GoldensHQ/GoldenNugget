import os
from shutil import rmtree
from typing import Optional

from src.controllers.archive_safety import package_matches
from src.controllers.xml_handler import delete_xml_value

from . import TemplateOption


class RemoveOption(TemplateOption):
    inverted: bool = False
    value: bool = False
    identifier: Optional[str] = None
    use_ca_id: bool = False

    def __init__(self, data: dict):
        super().__init__(data=data)
        for key in ('inverted', 'default_value', 'identifier', 'use_ca_id'):
            if key in data:
                setattr(self, 'value' if key == 'default_value' else key, data[key])

    def set_option(self, checked: bool):
        self.value = checked

    def is_hidden(self) -> bool:
        return (self.inverted and not self.value) or (not self.inverted and self.value)

    def apply(self, container_path: str):
        if not ((self.inverted and not self.value) or (not self.inverted and self.value)):
            return
        for file in self.files:
            for full_path in package_matches(container_path, file):
                if self.identifier != None:
                    delete_xml_value(file=full_path, id=self.identifier, use_ca_id=self.use_ca_id)
                elif os.path.isdir(full_path):
                    rmtree(path=full_path, ignore_errors=True)
                elif os.path.exists(full_path):
                    os.remove(path=full_path)
