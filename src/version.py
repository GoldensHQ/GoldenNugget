# control version here
# BETATYPE accepts "Private", "Public" and "None"
from src.beta_channel import (
    BETA_TYPES,
    BETATYPE,
    format_version,
    normalize_betatype,
)

App_Version = "10.1.1"
App_Build = 0

def display_version() -> str:
    return format_version(App_Version, App_Build, BETATYPE)

GNUGGET_VERSION = "GNUGGET_VERSION"
