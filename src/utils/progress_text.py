"""Parse restore/apply progress status strings.

shared by the GUI progress card and the CLI progress bar so both read the same
percent, ETA and stage labels from the status strings the backend emits.
"""

import re

STAGE_TITLES = {
    "prepare": "Preparing files",
    "backup": "Back up",
    "tweaks": "Apply changes",
    "restore": "Restore data",
    "media": "Restore photos & videos",
    "setup": "Set up & restart",
}

_PAREN_PERCENT = re.compile(r"\((\d+(?:\.\d+)?)\s*%\)")
_ANY_PERCENT = re.compile(r"(\d+(?:\.\d+)?)\s*%")


def find_percent(text: str) -> float | None:
    """Raw percent number in a status string, or None."""
    match = _PAREN_PERCENT.search(text) or _ANY_PERCENT.search(text)
    return float(match.group(1)) if match else None


def percent(text: str) -> int | None:
    """Rounded 0..100 percent in a status string, or None."""
    value = find_percent(text)
    if value is None:
        return None
    return max(0, min(100, round(value)))


def eta_line(text: str) -> str:
    """The "Time Left: ..." line from a status string, or ""."""
    return next((line for line in text.splitlines() if "Time Left:" in line), "")


def status_body(text: str, eta: str = "") -> str:
    """Status text without the ETA line, "DO NOT UNPLUG" and "(NN%)" suffix."""
    lines = [line for line in text.splitlines()
             if line != eta and line.strip() != "DO NOT UNPLUG"]
    body = _PAREN_PERCENT.sub("", "\n".join(lines))
    return _ANY_PERCENT.sub("", body)
