import json
import os
import platform
import sys

if os.environ.get('TEST_ARCH'):
    assert platform.machine() == os.environ['TEST_ARCH'], platform.machine()
assert sys.version_info[:2] == (3,15)
import PySide6

assert PySide6.__version__ == '6.12.0', PySide6.__version__
from PySide6.QtCore import QStandardPaths

QStandardPaths.setTestModeEnabled(True)
import hashlib
import ssl
from compression import zstd

import cv2
import numpy
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from PySide6.QtWidgets import QApplication

# The control-list pages (Daemons, Tweaks, Status Bar, PosterBoard, Icon
# Themes) render through QQuickWidget. A shared Qt wheel built without
# QtDeclarative bundles QtWidgets but not these bindings, so the frozen app
# only dies when a page is opened. Fail the smoke test at import instead.
from PySide6.QtQml import QQmlEngine  # noqa: F401
from PySide6.QtQuick import QQuickItem  # noqa: F401
from PySide6.QtQuickWidgets import QQuickWidget  # noqa: F401

cipher=Cipher(algorithms.AES(bytes(16)),modes.ECB()).encryptor()
assert cipher.update(bytes(16))+cipher.finalize()==bytes.fromhex('66e94bd4ef8a2c3b884cfa59ca342b2e')
assert zstd.decompress(zstd.compress(b'GoldenNugget'))==b'GoldenNugget'
assert len(hashlib.sha256(b'GoldenNugget').digest())==32
ssl.create_default_context()
assert cv2.cvtColor(numpy.zeros((2,2,3),dtype=numpy.uint8),cv2.COLOR_BGR2GRAY).shape==(2,2)
from types import SimpleNamespace

from src.gui.ios.daemons import IOSDaemonsContent
from src.tweaks.tweak_loader import load_daemons

# The in-process device engine is the whole point of the idevice branch: probe
# it exactly the way Phase 0/Phase 3 do, so a bundle that would fail on the
# first backup/restore can never ship.
from src.restore.native_restore import engine_status

sid_ok,sid_detail=engine_status()
assert sid_ok,f'simpleidevice native engine unavailable: {sid_detail}'
app=QApplication([])
load_daemons()
widget=IOSDaemonsContent(SimpleNamespace(settings=None,device_manager=None))
widget.resize(800,800)
widget.show()
app.processEvents()
widget.close()
print(json.dumps({'frozen':getattr(sys,'frozen',False),'numpy':numpy.__version__,'opencv':cv2.__version__,'gui':'ok','crypto':'ok','simpleidevice':os.path.basename(sid_detail)}))

print("MACOS_SMOKE_OK")
