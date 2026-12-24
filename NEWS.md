# GoldenNugget Release News

## 10.1.2

- Fix Windows protective backups when the backup path contains non-ASCII characters.
- Keep the device session open during startup retries and avoid retrying after data transfer begins.
- Bundle CA certificates for Mobile signing on Windows and reset installation controls after signing fails or is cancelled.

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
