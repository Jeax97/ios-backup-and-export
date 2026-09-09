#!/usr/bin/env bash
# Convenience wrapper: installs into ~/.local and reports missing dependencies.
# Equivalent to `make install`. Use `make install PREFIX=/usr/local` for system-wide.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
make install

missing=()
for p in usbmuxd ifuse; do command -v "$p" >/dev/null || missing+=("$p"); done
command -v idevicebackup2 >/dev/null || missing+=(libimobiledevice)
python3 -c 'import cryptography' 2>/dev/null || missing+=(python-cryptography)
python3 -c 'import PySide6'      2>/dev/null || missing+=(pyside6)
if [ ${#missing[@]} -gt 0 ]; then
  echo
  if command -v pacman >/dev/null; then
    echo "still needed:  sudo pacman -S --needed ${missing[*]}"
  else
    echo "still needed:  ${missing[*]}   (see the README for your distro)"
  fi
fi
