# control version here
# BETATYPE accepts "Private", "Public" and "None" (no channel) only
from src.beta_channel import (
    BETA_TYPES,  # noqa: F401 - re-exported via src.gui.version
    BETATYPE,
    format_version,
    normalize_betatype,  # noqa: F401 - re-exported via src.gui.version
)

App_Version = "10.0"
App_Build = 1

def display_version() -> str:
    # adds " (Private)"/" (Public)" after the version for user; a build with
    # no channel (BETATYPE=None) gets no suffix at all
    return format_version(App_Version, App_Build, BETATYPE)

# version stamp that being written into settings file
GNUGGET_VERSION = "GNUGGET_VERSION"
