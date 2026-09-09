# Changelog

## Unreleased

- Fix the backup progress bar sweeping 0-100 repeatedly. `idevicebackup2`'s
  only percentage output is its per-batch file-transfer bar, which restarts for
  every batch, so it was never overall progress. The bar now tracks bytes
  actually written to the destination volume against the data in use on the
  phone (`TotalDataCapacity` minus `AmountDataAvailable` — `TotalDataAvailable`
  reports a misleading figure), and shows written/total, throughput and an ETA.
  Incremental backups, where the total is unknowable up front, show a busy
  indicator with bytes written and rate instead.

## 1.0.0 — 2026-09-10

First release.

- `iphone-gui` — Qt (PySide6) interface: device status, pairing, encrypted
  backups with live progress, a file explorer with preview, and a Messages
  reader.
- `iphone-backup` — command-line wrapper around `idevicebackup2` with
  environment checks, pairing, encryption management and full/incremental runs.
- `iphone-explore` — reads iTunes-format backups, encrypted or not: keybag
  unlock, `Manifest.db` decryption, per-file AES-CBC decryption, search,
  extraction, camera-roll export, SQLite access and readable SMS/iMessage
  export (including iOS 16+ `attributedBody` messages).
- `iphone-mount` — `ifuse` wrapper for browsing a connected phone live.
- `tools/make-demo-backup.py` — generates a synthetic backup, so the tools can
  be tested and screenshotted without an iPhone.
- `tools/selftest.sh` — 28 checks covering both encrypted and plain backups.
