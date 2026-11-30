# control version here
# BETATYPE accepts "Private" and "Public" only
from src.beta_channel import (
    BETA_TYPES,
    BETATYPE,
    format_version,
    normalize_betatype,
)

App_Version = "10.0"
App_Build = 1
BETATYPE = "Public"

def display_version() -> str:
    # adds (private, public) after version for user
    return format_version(App_Version, App_Build, BETATYPE)

# version stamp that being written into settings file
GNUGGET_VERSION = "GNUGGET_VERSION"
