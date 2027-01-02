"""
tendie file.
It's there because a .tendies archive is a zip with descriptors/containers inside and the rest
of the code only needs its counts and extracted files. 
"""
import os, uuid, zipfile


class TendieFile:
    path: str
    name: str
    descriptor_cnt: int
    is_container: bool
    unsafe_container: bool
    loaded: bool
    auto_convert: bool  # pyright: ignore[reportRedeclaration]
    legacy_families: list  # pyright: ignore[reportRedeclaration]

    def __init__(self, path: str):
        self.path = path
        self.name = os.path.basename(path)
        self.descriptor_cnt = 0
        self.is_container = False
        self.unsafe_container = False
        self.loaded = False
        # user's answer to "convert or install as is"; None means the prompt never ran
        self.auto_convert: "bool | None" = None
        # legacy families found on import so the card can show the Convert switch
        self.legacy_families: "list[str]" = []

        with zipfile.ZipFile(path, mode="r") as archive:
            from src.controllers.archive_safety import checked_members
            checked_members(archive)
            for option in archive.namelist():
                if "__macosx/" in option.lower():
                    continue
                if "container" in option.lower():
                    self.is_container = True
                    if "PBFPosterExtensionDataStoreSQLiteDatabase.sqlite3" in option:
                        self.unsafe_container = True
                if "descriptor/" in option.lower():
                    item = option.lower().split("descriptor/")[1]
                    if item.count('/') == 1 and item.endswith('/'):
                        self.descriptor_cnt += 1
                elif "descriptors/" in option.lower():
                    item = option.lower().split("descriptors/")[1]
                    if item.count('/') == 1 and item.endswith('/'):
                        self.descriptor_cnt += 1

    def extract(self, output_dir: str):
        zip_output = os.path.join(output_dir, str(uuid.uuid4()))
        os.makedirs(zip_output)
        with zipfile.ZipFile(self.path, 'r') as zip_ref:
            # re-check at extract time, the archive could be swapped on disk
            from src.controllers.archive_safety import checked_members
            checked_members(zip_ref)
            zip_ref.extractall(zip_output)
        return zip_output
