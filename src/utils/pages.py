"""Shared page-identifier enum used by both the GUI and the backend reset flow.

Lives here so the backend (``device_manager`` reset pass) never imports the
GUI package.
"""

from enum import Enum


class Page(Enum):
    Home = 0
    Gestalt = 1
    EUEnabler = 2
    StatusBar = 3
    Springboard = 4
    InternalOptions = 5
    LiquidGlass = 6
    Daemons = 7
    Posterboard = 8
    Templates = 9
    RiskyTweaks = 10
    Tweaks = 11
    Apply = 12
    Settings = 13

    def getPageName(self) -> str:
        name_map = [
            "Home",
            "Mobile Gestalt",
            "Eligibility",
            "Status Bar",
            "Springboard",
            "Internal",
            "Liquid Glass",
            "Daemons",
            "PosterBoard",
            "Templates",
            "Resolution Modifications",
            "Tweaks",
            "Apply",
            "Settings"
        ]
        return name_map[self.value]

def get_resettable_pages(device_manager) -> list[Page]:
    # Status Bar is resettable on every supported version. On iOS 27 the
    # carrier override lives in StatusBarOverrides.archive and the reset record
    # SpringBoard unlinks brings the stock carrier name back, so the old
    # "no write permissions for Speakeasy flags" exclusion is stale. The
    # parameter is kept for callers (GUI/CLI) that still pass a device manager.
    pages = [Page.StatusBar, Page.Springboard, Page.LiquidGlass, Page.InternalOptions, Page.Daemons]
    # Templates: only once community tweaks from .batter templates have
    # written something to this iPhone (see community_tweaks.write_record).
    try:
        from src.tweaks.posterboard.community_tweaks import load_record
        if load_record(device_manager.get_current_device_udid()):
            pages.append(Page.Templates)
    except Exception:
        pass
    return pages
