"""
posterboard tweak.
It's there because posterboard needs its own apply path that adds descriptors to the database,
without that the wallpapers/templates never show up on device.
"""
# PEP 810: defer operation-only dependencies (Python 3.15+).
__lazy_modules__ = ("src.controllers", "src.controllers.aar.aar", "src.tweaks.posterboard")

import logging, os, plistlib, shutil, traceback, uuid
from random import randint
from shutil import copytree, rmtree

from src.controllers import video_handler
from src.controllers.aar.aar import wrap_in_aar
from src.controllers.files_handler import get_bundle_files
from src.controllers.plist_handler import set_plist_value
from src.devicemanagement.constants import Version
from src.exceptions.nugget_exception import NuggetException
from src.exceptions.posterboard_exceptions import PBTemplateException
from src.utils.file_to_restore import FileToRestore
from src.utils.i18n import QCoreApplication

from ..tweak_classes import Tweak
from . import posterboard_converter
from .pb_config_manager import DB_FILE_NAME, PBConfigManager, create_empty_posterboard_db
from .template_file import TemplateFile
from .tendie_file import TendieFile

# the video layer is rendered larger and off-centre so the tilt parallax has travel
VIDEO_DEPTH_SCALE, VIDEO_DEPTH_OFFSET_Y = 1.3, 40

# GUI handlers; headless runs fall back to defaults (src.gui.dialogs.posterboard_prompts)
_prompt_convert = None   # (tendie_name, families) -> bool
_show_warning = None     # (title, text) -> None
_show_error = None       # (title, text) -> None

_log = logging.getLogger("GoldenNugget.posterboard")


def install_ui(prompt_convert=None, warning=None, error=None) -> None:
    global _prompt_convert, _show_warning, _show_error
    if prompt_convert is not None:
        _prompt_convert = prompt_convert
    if warning is not None:
        _show_warning = warning
    if error is not None:
        _show_error = error


def prompt_legacy_convert(tendie_name: str, families: "list[str]") -> bool:
    if _prompt_convert is None:
        return True
    try:
        return bool(_prompt_convert(tendie_name, families))
    except Exception:
        return True


def _warn(title: str, text: str) -> None:
    if _show_warning is not None:
        _show_warning(title, text)
        return
    _log.warning("%s: %s", title, text)


def _error(title: str, text: str) -> None:
    if _show_error is not None:
        _show_error(title, text)
        return
    _log.error("%s: %s", title, text)


class PosterboardTweak(Tweak):
    MERCURY_EXTENSION = "com.apple.MercuryPoster"
    LEGACY_CONVERT_MIN_MAJOR = 27

    def __init__(self):
        super().__init__(key=None)
        self.tendies: list[TendieFile] = []
        self.videoThumbnail = None
        self.videoFile = None
        self.loop_video = True
        self.reverse_video = False
        self.use_foreground = False
        self.video_plane = "background"  # background / floating / foreground
        self.auto_convert_legacy = True
        self.calculationMode = 'linear'
        self.bundle_id = "com.apple.PosterBoard"
        self.resetModes = []
        self.full_reset = False
        self.structure_version = 61
        self.config_manager = PBConfigManager()

    def uses_domains(self):
        return (len(self.tendies) > 0 or self.videoFile != None
                or len(self.resetModes) > 0 or self.full_reset)

    def is_empty(self) -> bool:
        return not self.uses_domains()

    def verify_tendie(self, new_tendie: TendieFile, is_template: bool = False) -> bool:
        if new_tendie.descriptor_cnt + self.get_descriptor_count() <= 10:
            if is_template:
                raise Exception(QCoreApplication.tr("Wrong type of file"))
            else:
                self.tendies.append(new_tendie)
            if new_tendie.unsafe_container:
                _warn(QCoreApplication.tr("Warning"),
                      QCoreApplication.tr("NOTE: You may need to reset all wallpapers and then re-apply for this file to work."))
            return True
        return False

    def add_tendie(self, file: str, device_version: str = None):
        new_tendie = TendieFile(path=file)
        self._ask_legacy_convert(new_tendie, device_version)
        return self.verify_tendie(new_tendie)

    def _legacy_convert_supported(self, device_version: str) -> bool:
        if not device_version:
            return False
        try:
            return Version(str(device_version)).major >= self.LEGACY_CONVERT_MIN_MAJOR
        except Exception:
            return False

    def _ask_legacy_convert(self, new_tendie: TendieFile, device_version: str) -> None:
        # iOS 26 reads legacy packages as they are: no prompt there
        new_tendie.auto_convert = None
        new_tendie.legacy_families = []
        if not self.auto_convert_legacy:
            return
        try:
            families = posterboard_converter.legacy_families(new_tendie.path)
        except Exception:
            traceback.print_exc()
            return
        new_tendie.legacy_families = families
        if not families or not self._legacy_convert_supported(device_version):
            return
        new_tendie.auto_convert = prompt_legacy_convert(new_tendie.name, families)

    def tendie_needs_conversion(self, tendie: TendieFile) -> bool:
        return bool(getattr(tendie, "legacy_families", None))

    def tendie_convert_enabled(self, tendie: TendieFile) -> bool:
        return getattr(tendie, "auto_convert", True) is not False

    def set_tendie_convert(self, tendie: TendieFile, convert: bool) -> None:
        tendie.auto_convert = bool(convert)

    def add_template(self, file: str, version: str = None):
        try:
            new_template = TemplateFile(path=file, device_version=version)
            if new_template.domain != "com.apple.PosterBoard":
                raise PBTemplateException(file=file, message="This is not a PosterBoard template. Please import it on the Templates page.")
        except Exception as e:
            print(traceback.format_exc())
            _error(QCoreApplication.tr("Error"),
                   QCoreApplication.tr("Failed to load template") + f" {file}\n\n{str(e)}")
            return True
        return self.verify_tendie(new_template, is_template=True)

    def get_descriptor_count(self):
        return sum(tendie.descriptor_cnt for tendie in self.tendies)

    @classmethod
    def is_mercury(cls, restore_path: str) -> bool:
        # mercury identifiers stay byte-for-byte, rewriting them breaks the lookup chain
        parts = restore_path.split('/')
        return len(parts) > 6 and parts[6] == cls.MERCURY_EXTENSION

    def update_plist_id(self, file_path: str, file_name: str, randomizedID: int):
        if file_name == "com.apple.posterkit.provider.descriptor.identifier":
            return str(randomizedID).encode()
        elif file_name == "com.apple.posterkit.provider.contents.userInfo":
            # the key must be added, not overwritten, or WallpaperKit traps on nil
            return set_plist_value(file=os.path.join(file_path, file_name),
                                   key="wallpaperRepresentingIdentifier",
                                   value=str(randomizedID), recursive=False)
        elif file_name.endswith("Wallpaper.plist"):
            return set_plist_value(file=os.path.join(file_path, file_name), key="identifier", value=randomizedID, recursive=False)
        return None

    def recursive_add(self, files_to_restore: list[FileToRestore], curr_path: str,
                      restore_path: str = "", isAdding: bool = False,
                      randomizeUUID: bool = False, randomizedID: int = None):
        if not os.path.isdir(curr_path):
            return
        entries = sorted(os.listdir(curr_path))
        if isAdding and randomizeUUID and ("ordered-descriptor" in curr_path or "ordered-descriptors" in curr_path):
            r_id_list = sorted([(r := randint(9999, 99999)) + i for i in range(len(entries))], reverse=True)
        counter = 0
        for folder in entries:
            # only skip real finder/archive junk; a leading-dot descriptor plist is valid
            if folder == "__MACOSX" or folder == ".DS_Store" or folder.startswith("._"):
                continue
            if isAdding:
                folder_name = folder
                curr_randomized_id = randomizedID
                if randomizeUUID:
                    ordered = "ordered-descriptor" in curr_path or "ordered-descriptors" in curr_path
                    folder_name = str(uuid.uuid4()).upper()
                    if ordered:
                        curr_randomized_id = r_id_list[counter]
                        counter += 1
                    else:
                        curr_randomized_id = randint(9999, 99999)
                    self.config_manager.add_config(folder_name, restore_path.split('/')[6])
                    # third-party tendies ship without the identifier sidecar; stamp it so
                    # the three identity fields agree (see update_plist_id)
                    if (not self.is_mercury(restore_path)
                            and os.path.isdir(os.path.join(curr_path, folder))
                            and not os.path.exists(os.path.join(
                                curr_path, folder,
                                "com.apple.posterkit.provider.descriptor.identifier"))):
                        files_to_restore.append(FileToRestore(
                            contents=str(curr_randomized_id).encode(),
                            restore_path=f"{restore_path}/{folder_name}/"
                                         "com.apple.posterkit.provider.descriptor.identifier",
                            domain=f"AppDomain-{self.bundle_id}"))
                fullpath = os.path.join(curr_path, folder)
                if os.path.isfile(fullpath):
                    try:
                        if self.config_manager.file_needs_updated(folder):
                            continue
                        new_contents = None
                        contents_path = fullpath
                        if curr_randomized_id != None and not self.is_mercury(restore_path):
                            new_contents = self.update_plist_id(curr_path, folder, curr_randomized_id)
                            if new_contents != None:
                                contents_path = None
                        files_to_restore.append(FileToRestore(
                            contents=new_contents, contents_path=contents_path,
                            restore_path=f"{restore_path}/{folder_name}".replace("//", "/"),
                            domain=f"AppDomain-{self.bundle_id}"))
                    except IOError:
                        print(f"Failed to open file: {folder}")
                else:
                    if curr_path.endswith("versions") and "descriptor" in curr_path:
                        self.config_manager.cache_config_files()
                        for config_file in self.config_manager.config_files:
                            files_to_restore.append(FileToRestore(
                                contents=None,
                                contents_path=os.path.join(self.config_manager.config_files_folder, config_file),
                                restore_path=f"{restore_path}/{folder_name}/{config_file}",
                                domain=f"AppDomain-{self.bundle_id}"))
                    self.recursive_add(files_to_restore, fullpath, f"{restore_path}/{folder_name}",
                                       isAdding, randomizedID=curr_randomized_id)
            else:
                name = folder.lower()
                if name == "container":
                    # a container is a full data-store snapshot: walk it so descriptors route to configurations
                    self.recursive_add(files_to_restore, os.path.join(curr_path, folder), restore_path="/", isAdding=False)
                    return
                elif "descriptor" in name:
                    parent = os.path.basename(curr_path)
                    if parent.startswith("com.apple."):
                        ext = parent
                    elif "video" in name or "photos" in name:
                        ext = "com.apple.PhotosUIPrivate.PhotosPosterProvider"
                    elif "mercury" in name:
                        ext = "com.apple.MercuryPoster"
                    else:
                        ext = "com.apple.WallpaperKit.CollectionsPoster"
                    self.recursive_add(
                        files_to_restore, os.path.join(curr_path, folder),
                        restore_path=f"/Library/Application Support/PRBPosterExtensionDataStore/{self.structure_version}/Extensions/{ext}/configurations",
                        isAdding=True, randomizeUUID=True)
                else:
                    self.recursive_add(files_to_restore, os.path.join(curr_path, folder), isAdding=False)

    def create_live_photo_files(self, output_dir: str):
        if self.videoFile != None and not self.loop_video:
            source_dir = get_bundle_files("files/posterboard/1F20C883-EA98-4CCE-9923-0C9A01359721")
            video_output_dir = os.path.join(output_dir, "video-descriptor", "1F20C883-EA98-4CCE-9923-0C9A01359721")
            copytree(source_dir, video_output_dir, dirs_exist_ok=True)
            contents_path = os.path.join(video_output_dir, "versions", "0", "contents", "0EFB6A0F-7052-4D24-8859-AB22BADF2E93")
            video_path = os.path.join(contents_path, "output.layerStack", "portrait-layer_settling-video.MOV")
            if self.videoFile.lower().endswith('.mov'):
                shutil.copyfile(self.videoFile, video_path)
            else:
                video_handler.convert_to_mov(input_file=self.videoFile, output_file=video_path)
            wrap_in_aar(get_bundle_files("files/posterboard/contents.plist"), video_path,
                        os.path.join(contents_path, "input.segmentation", "segmentation.data.aar"))
            if self.videoThumbnail != None:
                with open(self.videoThumbnail, "rb") as thumb:
                    thumb_contents = thumb.read()
            else:
                raise NuggetException("No thumbnail heic selected!")
            for file in ["input.segmentation/asset.resource/Adjusted.HEIC",
                         "input.segmentation/asset.resource/proxy.heic",
                         "output.layerStack/portrait-layer_background.HEIC"]:
                with open(os.path.join(contents_path, *(file.split("/"))), "wb") as overriding:
                    overriding.write(thumb_contents)
            del thumb_contents

    def create_video_loop_files(self, output_dir: str, update_label=lambda x: None):
        if not (self.videoFile and self.loop_video):
            return
        source_dir = get_bundle_files("files/posterboard/VideoCAML")
        video_output_dir = os.path.join(output_dir, "descriptor", "VideoCAML")
        copytree(source_dir, video_output_dir, dirs_exist_ok=True)
        contents_path = os.path.join(video_output_dir, "versions", "1", "contents", "9183.Custom-390w-844h@3x~iphone.wallpaper")
        if self.use_foreground:
            # legacy branch: swap the floating layer over the background one
            bg_path = os.path.join(contents_path, "9183.Custom_Background-390w-844h@3x~iphone.ca")
            contents_path = os.path.join(contents_path, "9183.Custom_Floating-390w-844h@3x~iphone.ca")
            rmtree(bg_path, ignore_errors=True)
            os.rename(contents_path, bg_path)
            layer_name = "Floating"
        else:
            plane = (self.video_plane or "background").lower()
            suffix = {
                "background": "9183.Custom_Background-390w-844h@3x~iphone.ca",
                "floating": "9183.Custom_Floating-390w-844h@3x~iphone.ca",
                "foreground": "9183.Custom_Foreground-390w-844h@3x~iphone.ca",
            }.get(plane)
            if suffix is None:
                raise PBTemplateException(f"Unknown video_plane {self.video_plane!r}; expected "
                                          "background, floating or foreground")
            contents_path = os.path.join(contents_path, suffix)
            layer_name = plane.capitalize()
        print(f"path at {contents_path}, creating caml")
        # oversized and off-centre gives the parallax some travel
        video_handler.create_caml(
            video_path=self.videoFile, output_file=contents_path,
            auto_reverses=self.reverse_video, calculationMode=self.calculationMode,
            update_label=update_label, bounds_scale=VIDEO_DEPTH_SCALE,
            offset_y=VIDEO_DEPTH_OFFSET_Y, layer_name=layer_name)

    def apply_tweak(self, files_to_restore: list[FileToRestore], output_dir: str,
                    templates: list[TemplateFile], version: str, force_pb_refresh: bool,
                    update_label=lambda x: None):
        # the store structure version comes from the fetched DB; 61 is the oldest layout
        self.structure_version = self.config_manager.structure_version if (
            getattr(self.config_manager, "structure_version", 0)) else 61
        defaults = {
            "PBF_LOCALE_DID_CHANGE": False,
            "PBF_RESET_FILE_PROTECTIONS": True,
        }
        if Version(version) >= Version("26.4"):
            defaults["PersistedPosterContainerBundleIdentifiers"] = ["com.apple.Posters.CollectionsPosterApp"]
            defaults["CompletedPosterBundleIdentifierMigrations"] = [
                "com.apple.Posters.UnityPosterApp.ExtragalacticPoster",
                "com.apple.Posters.WeatherPosterApp.WeatherPoster",
                "com.apple.Posters.UnityPosterApp.Unity2025Poster",
                "com.apple.Posters.UnityPosterApp.UnityPosterExtension",
                "com.apple.Posters.UnityPosterApp.RhizomePoster",
                "com.apple.Posters.KaleidoscopePosterApp.KaleidoscopePoster",
            ]

        def add_prefs():
            files_to_restore.append(FileToRestore(
                contents=plistlib.dumps(defaults, fmt=plistlib.PlistFormat.FMT_BINARY),
                restore_path="/Library/Preferences/com.apple.PosterBoard.unprotectedUserDefaults.plist",
                domain=f"AppDomain-{self.bundle_id}"))

        if self.full_reset:
            update_label(QCoreApplication.tr("Resetting PosterBoard..."))
            # zero files keep /61 a real directory so the sqlite injection lands cleanly
            for wp in (f"/{self.structure_version}/Extensions",
                       f"/{self.structure_version}/GalleryCache",
                       f"/{self.structure_version}/Backups"):
                files_to_restore.append(FileToRestore(
                    contents=b"", restore_path=f"/Library/Application Support/PRBPosterExtensionDataStore{wp}",
                    domain=f"AppDomain-{self.bundle_id}"))
            empty_db = create_empty_posterboard_db(os.path.join(output_dir, "empty_posterboard.sqlite3"))
            db_path = (f"/Library/Application Support/PRBPosterExtensionDataStore/"
                       f"{self.structure_version}/{DB_FILE_NAME}")
            files_to_restore.append(FileToRestore(contents=None, contents_path=empty_db,
                                                  restore_path=db_path, domain=f"AppDomain-{self.bundle_id}"))
            for wal_suffix in ("-wal", "-shm"):
                files_to_restore.append(FileToRestore(contents=b"", restore_path=db_path + wal_suffix,
                                                      domain=f"AppDomain-{self.bundle_id}"))
            add_prefs()
            return
        elif len(self.resetModes) > 0:
            file_paths = []
            for mode in self.resetModes:
                if mode == "Collections":
                    file_paths.append(f"/{self.structure_version}/Extensions/com.apple.WallpaperKit.CollectionsPoster/descriptors")
                    file_paths.append(f"/{self.structure_version}/Extensions/com.apple.MercuryPoster/descriptors")
                elif mode == "Suggested Photos":
                    file_paths.append(f"/{self.structure_version}/Extensions/com.apple.PhotosUIPrivate.PhotosPosterProvider/descriptors")
                elif mode == "Gallery Cache":
                    file_paths.append(f"/{self.structure_version}/GalleryCache")
                else:
                    file_paths.append("")
            for file_path in file_paths:
                files_to_restore.append(FileToRestore(
                    contents=b"", restore_path=f"/Library/Application Support/PRBPosterExtensionDataStore{file_path}",
                    domain=f"AppDomain-{self.bundle_id}"))
            return
        # tweaks-only .batter templates restore in their own domain, not here
        pb_templates = [t for t in templates
                        if t.domain in ('com.apple.PosterBoard', 'AppDomain-com.apple.PosterBoard')]
        if len(self.tendies) == 0 and len(pb_templates) == 0 and self.videoFile == None:
            return
        update_label(QCoreApplication.tr("Generating PosterBoard Video..."))
        self.create_live_photo_files(output_dir)
        self.create_video_loop_files(output_dir, update_label=update_label)
        extracted: list[tuple[str, bool]] = []
        for tendie in self.tendies:
            update_label(QCoreApplication.tr("Extracting tendie {0}...").format(tendie.name))
            extracted.append((tendie.extract(output_dir=output_dir),
                              self.tendie_convert_enabled(tendie)))
        for template in pb_templates:
            update_label(QCoreApplication.tr("Configuring template {0}...").format(template.name))
            extracted.append((template.extract(output_dir=output_dir), True))
        update_label(QCoreApplication.tr("Adding tendies..."))
        # gate on the apply target's version, the import-time choice may be stale
        if self.auto_convert_legacy and self._legacy_convert_supported(version):
            try:
                for root, convert in extracted:
                    if not convert:
                        print(f"Left {os.path.basename(root)} in its original legacy format (installed as is)")
                        continue
                    for item in posterboard_converter.convert_tree(root):
                        print(f"Converted legacy wallpaper {item.get('wallpaper')} to "
                              f"{item.get('screen')} (planes={item.get('planes')})")
                    for item in posterboard_converter.rename_descriptors_to_skeleton(root):
                        print(f"Renamed wallpaper to {item.get('wallpaper')} "
                              f"(planes={item.get('planes')})")
            except Exception:
                print(traceback.format_exc())
        self.config_manager.start_staging()
        self.recursive_add(files_to_restore, curr_path=output_dir)
        staged_db_path = self.config_manager.update_sqlite()
        db_path = f"/Library/Application Support/PRBPosterExtensionDataStore/{self.structure_version}/{DB_FILE_NAME}"
        files_to_restore.append(FileToRestore(contents=None, contents_path=staged_db_path,
                                              restore_path=db_path, domain=f"AppDomain-{self.bundle_id}"))
        # the store is WAL mode; 0-byte companions so stale frames never replay
        for wal_suffix in ("-wal", "-shm"):
            files_to_restore.append(FileToRestore(contents=b"", restore_path=db_path + wal_suffix,
                                                  domain=f"AppDomain-{self.bundle_id}"))
        if force_pb_refresh:
            add_prefs()
        update_label(QCoreApplication.tr("Adding other tweaks..."))
