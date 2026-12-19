# control version here
# BETATYPE accepts "Private", "Public" and "None"
from src.beta_channel import (
    BETA_TYPES,  # noqa: F401 - re-exported via src.gui.version
    BETATYPE,
    format_version,
    normalize_betatype,  # noqa: F401 - re-exported via src.gui.version
)

App_Version = "10.1"
App_Build = 0

def display_version() -> str:
    return format_version(App_Version, App_Build, BETATYPE)

GNUGGET_VERSION = "GNUGGET_VERSION"
