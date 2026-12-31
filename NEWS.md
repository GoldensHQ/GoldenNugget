# GoldenNugget Release News

## 10.0

PLACEHOLDER

## 10.1.1
Small yet big update
## General
- Rework Icon Themes page and its pop ups (QML Migration)
- Optimize app
- Mark QtWidgets components as to be rewritten
- Add Herobrine
- Remove dead code
- Remove Apply Baseline
- Merge upstream libimobiledevice into simpleidevice
## Bug Fixes
- Add retry on AFC failures
- Stop crash reporter for counting all errors as critical
## 10.3
## General
- Preserve unrelated preferences during iOS 26 apply
- Cleanup repo root
- Rework "Connection Placeholder"
- Purge unverified tweaks
- Remove "Preview On IPhone" feature
- Add exit guard 
- Remove backupd for being dangerous
- Update simpleidevice to 1.5.1
- Move many features from GoldenNugget into simpleidevice backend (should speed up)
## Bug Fixes
- Prevent apply from failing on one file (resolves issue #111)
- Fix freeze on exit
- Fix scaling issues on Wayland
- Fix infinite hangs during phase 1
- Fix smooth scroll on Wayland (idk did it work)
- Fix missing icon on PosterBoard wallpaper card 
- Fix Bottom Card goes blank after downloading wallpaper
- Prevent segfaults during AFC backup/restore (simpleidevice)
- Serialize TLS-PSK SSL_read/SSL_write and fix teardown UAF (simpleidevice)


