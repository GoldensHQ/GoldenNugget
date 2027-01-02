"""
hidden features.
It's there because hotload can hide a whole feature on a device and both the GUI and the preset
loader must ask the same place.
"""
from src.controllers.hotload import HotLoad
from src.devicemanagement.data_singleton import DataSingleton
from src.utils.i18n import QCoreApplication


def _hotload() -> HotLoad:
    try:
        app = QCoreApplication.instance()
        window = getattr(app, "main_window", None)
        settings = getattr(window, "settings", None) if window is not None else None
    except Exception:
        settings = None
    return HotLoad(settings)


def _current_device() -> tuple:
    current = DataSingleton().current_device
    return (current.version if current is not None else ""), (current.model if current is not None else "")


def current_hidden_feature_names() -> set:
    version, model = _current_device()
    return _hotload().hidden_features(device_version=version, device_model=model)


def current_hidden_tweak_names() -> set:
    version, model = _current_device()
    return _hotload().hidden_tweak_names(device_version=version, device_model=model)
