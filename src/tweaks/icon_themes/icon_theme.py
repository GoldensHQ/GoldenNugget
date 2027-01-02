"""data model for one icon theme (one WebClip per themed app)"""


class IconTheme:
    # bundle_id is the real app id; display_name "" hides the label; icon_path/icon_data hold the png
    def __init__(self, bundle_id: str, display_name: str = "",
                 icon_path: str = "", icon_data: bytes = None):
        self.bundle_id = bundle_id
        self.display_name = display_name
        self.icon_path = icon_path
        self.icon_data = icon_data

    def get_icon_data(self) -> bytes:
        if self.icon_data is not None:
            return self.icon_data
        if self.icon_path:
            with open(self.icon_path, "rb") as f:
                self.icon_data = f.read()
            return self.icon_data
        return None

    def folder(self) -> str:
        return f"Cowabunga_{self.bundle_id},{self.display_name}.webclip"
