class PBConfigItem:
    def __init__(self, uuid: str, ext: str, set_selected: bool=False):
        self.uuid = uuid
        self.extension = ext
        self.posterId = 0
        self.set_selected = set_selected

    def to_dict(self) -> dict:
        return {"uuid": self.uuid, "extension": self.extension}
    
    def to_str(self) -> str:
        return f'{self.uuid}  ({self.extension})'

    @classmethod
    def from_dict(cls, data):
        """Build an item from a stored value, or return None when unusable.

        Saved values come from different build generations (a JSON list of
        maps today, a Qt ``@Variant`` blob from the old QSettings store), so a
        damaged or unexpected entry must never abort the whole load.
        """
        if isinstance(data, PBConfigItem):
            return cls(uuid=data.uuid, ext=data.extension, set_selected=False)
        if isinstance(data, dict):
            uuid = data.get("uuid") or data.get("UUID")
            ext = data.get("extension") or data.get("ext") or data.get("providerId")
        elif isinstance(data, (list, tuple)) and len(data) >= 2:
            uuid, ext = data[0], data[1]
        elif isinstance(data, str):
            uuid, ext = data, ""
        else:
            return None
        if not isinstance(uuid, str) or not uuid.strip():
            return None
        return cls(uuid=uuid.strip(), ext=str(ext or ""), set_selected=False)
