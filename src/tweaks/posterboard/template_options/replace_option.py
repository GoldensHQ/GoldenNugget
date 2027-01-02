import os
from typing import Optional

from src.controllers.archive_safety import package_matches
from src.exceptions.nugget_exception import NuggetException
from src.utils.i18n import QCoreApplication

from . import TemplateOption


class ReplaceOption(TemplateOption):
    allowed_files: str
    button_label: str = "Import"
    required: bool = False
    value: Optional[str] = None

    def __init__(self, data: dict):
        super().__init__(data=data)
        self.allowed_files = data['allowed_files']
        self.button_label = data.get('button_label', f"Import {self.allowed_files}")
        if 'required' in data:
            self.required = data['required']
        self.value = None

    def apply(self, container_path: str):
        if self.value == None:
            if not self.required:
                return
            raise NuggetException(QCoreApplication.tr("Error applying template:\n\nNo selected file for required option") + f" {self.label}")
        with open(os.path.join(container_path, self.value), "rb") as in_file:
            contents = in_file.read()
        for file in self.files:
            for full_path in package_matches(container_path, file):
                with open(full_path, "wb") as out_file:
                    out_file.write(contents)
