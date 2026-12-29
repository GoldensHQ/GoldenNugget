"""Compile tweak selections into owned restore artifacts before device restore."""
import inspect
import logging
import plistlib
import time
from dataclasses import dataclass, field
from functools import singledispatch
from tempfile import TemporaryDirectory
from typing import Callable, Mapping

from packaging.version import Version

from src.controllers.path_handler import fix_windows_path
from src.devicemanagement.device_capabilities import has_dynamic_island
from src.exceptions.nugget_exception import NuggetException
from src.tweaks.basic_plist_locations import FileLocation
from src.tweaks.compatibility import hardware_reasons
from src.tweaks.icon_themes.icon_themes_tweak import IconThemesTweak
from src.tweaks.posterboard.device_overrides import PosterKitOverrides
from src.tweaks.posterboard.posterboard_tweak import PosterboardTweak
from src.tweaks.posterboard.template_options.templates_tweak import TemplatesTweak
from src.tweaks.registry import (
    HOME_PREFIX,
    SPECS_BY_ID,
    InstalledAppSuggestionsBlacklist,
    managed_pref_target,
)
from src.tweaks.siri_ai import SiriAITweak
from src.tweaks.status_bar.status_bar_tweak import StatusBarTweak
from src.tweaks.tweak_classes import (
    AdvancedPlistTweak,
    BasicPlistTweak,
    NullifyFileTweak,
    ResearchOnlyTweak,
    ReversibleBooleanPlistTweak,
    SettingsPreferenceTweak,
)
from src.tweaks.tweak_names import TweakID
from src.utils.i18n import QCoreApplication
from src.utils.preference_reset import PreferenceKeyReset

log = logging.getLogger("GoldenNugget.compiler")


@dataclass(frozen=True)
class CompilationContext:
    store: Mapping
    version: str
    model: str
    templates: list
    force_pb_refresh: bool
    prepare_setup: Callable
    concat_file: Callable
    add_community_files: Callable
    update_label: Callable
    udid: str = ''
    preference_baseline: Mapping | None = None


@dataclass
class TweakArtifacts:
    files: list = field(default_factory=list)
    temporary_dirs: list = field(default_factory=list)
    community_writes: tuple = field(default_factory=lambda: ({}, {}))

    def close(self):
        for directory in self.temporary_dirs:
            self._discard(directory)
        self.temporary_dirs.clear()

    @staticmethod
    def _discard(directory):
        # A leftover temp dir is not an app failure: Windows keeps files
        # locked briefly after close (mmap handles, antivirus scans), so a
        # failed rmtree is retried before giving up with a warning instead of
        # an ERROR traceback in the user's log.
        for attempt in range(3):
            try:
                directory.cleanup()
                return
            except OSError as error:
                if attempt == 2:
                    log.warning(
                        "Could not remove temporary tweak artifacts at %s: %s",
                        directory.name, error)
                else:
                    time.sleep(0.2)


@dataclass
class _Compilation:
    context: CompilationContext
    artifacts: TweakArtifacts = field(default_factory=TweakArtifacts)
    plists: dict = field(default_factory=dict)
    ownership: dict = field(default_factory=dict)
    raw_files: dict = field(default_factory=dict)
    removed: dict = field(default_factory=dict)


def _prune_removed_keys(values, removed):
    if not removed or not values:
        return values
    return {key: value for key, value in values.items()
            if (key,) not in removed}


def _compiled_preference_payload(values, removed):
    """Plist bytes, or a keyed-reset marker when keys are explicitly removed."""
    if removed:
        changes = plistlib.dumps(values) if values else None
        return PreferenceKeyReset(removed, changes=changes)
    return plistlib.dumps(values)


def _merge_preference_baseline(location, values, preference_baseline):
    """Merge tweak keys onto the device's current plist baseline (iOS 26.x).

    iOS 27+ merges preference tweaks through the protective backup
    (_prepare_preference_merges). The iOS 26.x plain sparse restore has no
    such baseline, so without this merge the whole plist is replaced by only
    the tweak keys and unrelated user settings (time format, keyboard, first
    weekday, ...) are reset to defaults.
    """
    baseline = (preference_baseline or {}).get(location.value)
    if not isinstance(baseline, dict):
        return values

    def merge(base, patch):
        out = dict(base)
        for name, value in patch.items():
            if (isinstance(out.get(name), dict) and isinstance(value, dict)
                    and "$archiver" not in out[name] and "$archiver" not in value):
                out[name] = merge(out[name], value)
            else:
                out[name] = value
        return out

    return merge(baseline, values)


@singledispatch
def compile_one(tweak, tweak_id, state):
    raise TypeError(f"No compiler registered for {type(tweak).__name__}")


@compile_one.register(BasicPlistTweak)
@compile_one.register(AdvancedPlistTweak)
@compile_one.register(ReversibleBooleanPlistTweak)
def _compile_plist(tweak, tweak_id, state):
    state.plists = tweak.apply_tweak(state.plists)
    state.ownership[tweak.file_location] = tweak.owner


@compile_one.register(NullifyFileTweak)
def _compile_nullify(tweak, tweak_id, state):
    tweak.apply_tweak(state.raw_files)


@compile_one.register(SettingsPreferenceTweak)
def _compile_settings(_tweak, _tweak_id, state):
    # Settings-backed tweaks (supervision switch / organization name) have
    # no device plist payload; their values already live in the Settings
    # store.
    return None


@compile_one.register(PosterboardTweak)
@compile_one.register(TemplatesTweak)
def _compile_package(tweak, tweak_id, state):
    context = state.context
    directory = TemporaryDirectory()
    state.artifacts.temporary_dirs.append(directory)
    tweak.apply_tweak(files_to_restore=state.artifacts.files,
                      output_dir=fix_windows_path(directory.name),
                      templates=context.templates, version=context.version,
                      force_pb_refresh=context.force_pb_refresh,
                      update_label=context.update_label)


@compile_one.register(IconThemesTweak)
def _compile_icons(tweak, tweak_id, state):
    tweak.apply_tweak(files_to_restore=state.artifacts.files,
                      update_label=state.context.update_label)


@compile_one.register(StatusBarTweak)
def _compile_status_bar(tweak, tweak_id, state):
    apply = tweak.apply_ios27_tweak if Version(state.context.version) >= Version("27.0") else tweak.apply_classic_tweak
    apply(state.artifacts.files)


@compile_one.register(SiriAITweak)
def _compile_siri(tweak, tweak_id, state):
    if not tweak.enabled:
        return
    peer = TweakID.ResetSiriAIOverrides if tweak_id == TweakID.SiriAI else TweakID.SiriAI
    if state.context.store[peer].enabled:
        raise NuggetException("Choose either Siri AI or Reset Siri AI Overrides, not both.")
    tweak.apply_tweak(state.artifacts.files, state.context.version, state.context.model)


@compile_one.register(PosterKitOverrides)
async def _compile_posterkit(tweak,tweak_id,state):
    if not tweak.enabled or not tweak.value:
        return
    context=state.context
    if not context.store[TweakID.PosterBoard].is_empty() or context.templates:
        raise NuggetException('Apply PosterKit settings separately from wallpaper imports and resets.')
    from src.restore.posterboard_backup import pull_posterboard_container
    directory=TemporaryDirectory()
    state.artifacts.temporary_dirs.append(directory)
    context.update_label(QCoreApplication.tr('Fetching current wallpaper configurations...'))
    await pull_posterboard_container(context.udid,directory.name,update_label=context.update_label)
    state.artifacts.files.extend(tweak.stage(directory.name))


@compile_one.register(ResearchOnlyTweak)
def _compile_research(tweak,tweak_id,state):
    if tweak.enabled:
        raise NuggetException(tweak.reason)


async def compile_tweaks(context: CompilationContext, hotload, unavailable=()) -> TweakArtifacts:
    state = _Compilation(context)
    store, version, model = context.store, context.version, context.model
    skipped = []
    hidden = hotload.hidden_tweak_names(device_version=version, device_model=model)
    try:
        for tweak_id, tweak in store.items():
            if tweak_id in unavailable:
                continue
            spec = SPECS_BY_ID.get(tweak_id)
            if spec is not None and spec.experimental and (spec.unavailable_reason or hardware_reasons(spec, model)):
                continue
            if tweak_id in (TweakID.Daemons, TweakID.ClearScreenTimeAgentPlist) and not store[TweakID.Daemons].enabled:
                continue
            if tweak_id in (TweakID.SBAlwaysShowSystemApertureInSnapshots, TweakID.HideDICompletely) and not has_dynamic_island(model):
                continue
            if tweak_id.name in hidden or hotload.rule_for(tweak_id, device_version=version, device_model=model) is not None:
                skipped.append(tweak_id)
                continue
            if isinstance(tweak,InstalledAppSuggestionsBlacklist) and tweak.enabled:
                await tweak.prepare_for_device(context.udid)
            result=compile_one(tweak, tweak_id, state)
            if inspect.isawaitable(result):
                await result
            removed_keys = getattr(tweak, "removed_keys", None)
            if callable(removed_keys):
                keys = tuple(removed_keys())
                location = getattr(tweak, "file_location", None)
                if keys and location is not None:
                    state.removed.setdefault(location, set()).update(
                        (key,) for key in keys)

        community_plists, community_files = {}, {}
        if TweakID.Templates in store and TweakID.Templates not in skipped:
            community_plists, community_files = store[TweakID.Templates].community_writes(version)
        state.artifacts.community_writes = dict(community_plists), dict(community_files)
        if skipped:
            context.update_label(QCoreApplication.tr("Skipped HotLoad-flagged tweaks: ") +
                                 ", ".join(sorted(item.name for item in skipped)))
        daemon = store.get(TweakID.Daemons)
        if daemon is not None:
            forced = hotload.disabled_daemon_keys(device_version=version, device_model=model) - daemon.never_enable
            if forced:
                state.plists.setdefault(FileLocation.disabledDaemons, {}).update(dict.fromkeys(forced, True))
                state.ownership[FileLocation.disabledDaemons] = 0

        context.update_label(QCoreApplication.tr("Generating backup..."))
        is_ios27 = Version(version) >= Version("27.0")
        await context.prepare_setup(state.artifacts.files)
        global_locations = (FileLocation.globalPreferences,
                            FileLocation.globalPreferencesHomeDomain)
        for location, values in state.plists.items():
            if location in global_locations:
                continue
            owner = state.ownership.get(location, 501)
            removed = state.removed.get(location, set())
            if location.value in community_plists:
                community_values = community_plists.pop(location.value)[0]
                values = {**community_values, **values}
            values = _prune_removed_keys(values, removed)
            if not values and not removed:
                continue
            if not is_ios27 and not removed:
                values = _merge_preference_baseline(
                    location, values, context.preference_baseline)
            payload = _compiled_preference_payload(values, removed)
            context.concat_file(contents=payload, path=location.value,
                                files_to_restore=state.artifacts.files, owner=owner, group=owner)
            mirror = managed_pref_target(location.value) if is_ios27 else None
            if mirror:
                context.concat_file(contents=payload, path=f"{HOME_PREFIX}{mirror}",
                                    files_to_restore=state.artifacts.files, owner=501, group=501)

        # .GlobalPreferences is special: managed keys are also written to the
        # HomeDomain copy, which is the same file native .GlobalPreferences
        # tweaks target. Combine every source before emitting so neither the
        # managed-derived keys nor a native/community key silently overwrites
        # the other (merge_duplicates used to merge the two payloads later).
        managed_gp = FileLocation.globalPreferences
        native_gp = FileLocation.globalPreferencesHomeDomain
        managed_values = dict(state.plists.get(managed_gp, {}))
        managed_removed = set(state.removed.get(managed_gp, set()))
        managed_owner = state.ownership.get(managed_gp, 501)
        if managed_gp.value in community_plists:
            community_values, community_owner = community_plists.pop(managed_gp.value)
            if managed_gp not in state.ownership:
                managed_owner = community_owner
            managed_values = {**community_values, **managed_values}
        managed_values = _prune_removed_keys(managed_values, managed_removed)
        if managed_values or managed_removed:
            managed_payload_values = managed_values
            if not is_ios27 and managed_values and not managed_removed:
                managed_payload_values = _merge_preference_baseline(
                    managed_gp, managed_values, context.preference_baseline)
            context.concat_file(
                contents=_compiled_preference_payload(managed_payload_values, managed_removed),
                path=managed_gp.value, files_to_restore=state.artifacts.files,
                owner=managed_owner, group=managed_owner)

        native_values = dict(state.plists.get(native_gp, {}))
        native_removed = set(state.removed.get(native_gp, set()))
        if native_gp.value in community_plists:
            community_values, _ = community_plists.pop(native_gp.value)
            native_values = {**community_values, **native_values}
        native_values = _prune_removed_keys(native_values, native_removed)
        home_values = _prune_removed_keys(
            {**native_values, **managed_values},
            native_removed | managed_removed)
        home_removed = native_removed | managed_removed
        if home_values or home_removed:
            home_payload_values = home_values
            if not is_ios27 and home_values and not home_removed:
                home_payload_values = _merge_preference_baseline(
                    native_gp, home_values, context.preference_baseline)
            context.concat_file(
                contents=_compiled_preference_payload(home_payload_values, home_removed),
                path=native_gp.value, files_to_restore=state.artifacts.files,
                owner=501, group=501)
        for location, data in state.raw_files.items():
            context.concat_file(contents=data, path=location.value,
                                files_to_restore=state.artifacts.files, owner=501, group=501)
            mirror = managed_pref_target(location.value) if is_ios27 else None
            if mirror:
                context.concat_file(contents=data, path=f"{HOME_PREFIX}{mirror}",
                                    files_to_restore=state.artifacts.files, owner=501, group=501)
        context.add_community_files(community_plists, community_files, state.artifacts.files, is_ios27)
        return state.artifacts
    except BaseException:
        state.artifacts.close()
        raise
