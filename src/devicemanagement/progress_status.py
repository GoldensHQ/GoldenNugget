"""Status text with optional backup-category metadata; remains string-compatible."""

# Emitted by the reconnect wait *after* the device has been rebooted. The GUI
# uses it to tell a genuine "device needs you" wait apart from the passcode
# prompts that happen during the pre-reboot backup.
REBOOT_WAIT_MESSAGE = "Waiting for device after reboot"


def is_waiting_after_reboot(text: str) -> bool:
    """Whether ``text`` comes from the post-reboot reconnect wait."""
    return REBOOT_WAIT_MESSAGE in text


class OperationStatus(str):
    def __new__(cls, text, category, *, reset_eta: bool = False):
        instance = super().__new__(cls, text)
        instance.category = category
        instance.reset_eta = bool(reset_eta)
        return instance


class BackupStatus(OperationStatus):
    pass


class AfcProgress(float):
    """Numeric progress from the AFC photo/video channel (0..100)."""

    def __new__(cls, value):
        instance = super().__new__(cls, value)
        instance.percent = float(value)
        return instance
