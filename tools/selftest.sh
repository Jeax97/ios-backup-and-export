#!/usr/bin/env bash
# Self-test: builds a synthetic backup and exercises every command against it.
# Needs no iPhone. Run with: make check
set -uo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
PASS=0 FAIL=0

ok()   { printf '  \033[32mok\033[0m   %s\n' "$1"; PASS=$((PASS+1)); }
bad()  { printf '  \033[31mFAIL\033[0m %s\n' "$1"; FAIL=$((FAIL+1)); }
t()    { local name="$1"; shift; if "$@" >/dev/null 2>&1; then ok "$name"; else bad "$name"; fi; }
tno()  { local name="$1"; shift; if "$@" >/dev/null 2>&1; then bad "$name"; else ok "$name"; fi; }

echo "building demo backups in $TMP"
python3 tools/make-demo-backup.py "$TMP/enc" --password demo   >/dev/null || exit 1
python3 tools/make-demo-backup.py "$TMP/plain" --plain          >/dev/null || exit 1

export IPHONE_BACKUP_PASSWORD=demo
E="./iphone-explore -b $TMP/enc"

echo
echo "encrypted backup"
t "info"                 $E info
t "domains"              $E domains
t "ls (root)"            $E ls
t "ls (nested)"          $E ls CameraRollDomain/Media/DCIM/100APPLE
t "find by glob"         $E find '*.JPG'
t "find by substring"    $E find whatsapp
t "cat"                  $E cat HomeDomain/Documents/notes/todo.txt
t "apps"                 $E apps
t "sms"                  $E sms -n 5
t "sms filter"           $E sms -w Weekend
t "db --sql"             $E db HomeDomain/Library/SMS/sms.db --sql "select count(*) from message"
t "get file"             $E get CameraRollDomain/Media/DCIM/100APPLE/IMG_0001.JPG "$TMP/out/"
t "get subtree"          $E get CameraRollDomain/Media "$TMP/sub"
t "photos"               $E photos -o "$TMP/pics"
t "export domain"        $E export -d HomeDomain -o "$TMP/exp"
tno "wrong password rejected" env IPHONE_BACKUP_PASSWORD=wrong ./iphone-explore -b "$TMP/enc" --no-cache info

echo
echo "content integrity"
if [ "$(file -b "$TMP/out/IMG_0001.JPG" | cut -d, -f1)" = "JPEG image data" ]; then
  ok "decrypted JPEG is a valid JPEG"
else
  bad "decrypted JPEG is a valid JPEG"
fi
if $E cat HomeDomain/Documents/notes/todo.txt 2>/dev/null | grep -q "renew passport"; then
  ok "decrypted text matches what was written"
else
  bad "decrypted text matches what was written"
fi
if $E sms -n 20 2>/dev/null | grep -q "map link for the cabin"; then
  ok "attributedBody messages are readable"
else
  bad "attributedBody messages are readable"
fi
if [ "$(find "$TMP/pics" -type f | wc -l)" -ge 9 ]; then
  ok "camera roll exported"
else
  bad "camera roll exported"
fi

echo
echo "plain backup"
t "info (no password)"   ./iphone-explore -b "$TMP/plain" info
t "cat (no password)"    ./iphone-explore -b "$TMP/plain" cat HomeDomain/Documents/notes/todo.txt

echo
echo "other commands"
t "iphone-backup help"   ./iphone-backup help
t "iphone-backup check"  ./iphone-backup check
t "iphone-mount help"    ./iphone-mount help
t "shell (piped)"        bash -c "printf 'ls\ncd HomeDomain\nls\nexit\n' | $E shell"

if python3 -c "import PySide6" 2>/dev/null; then
  echo
  echo "gui"
  t "gui imports" env QT_QPA_PLATFORM=offscreen python3 -c "
import importlib.util, importlib.machinery
s = importlib.util.spec_from_loader('g', importlib.machinery.SourceFileLoader('g', 'iphone-gui'))
m = importlib.util.module_from_spec(s); s.loader.exec_module(m)"
  t "gui opens a backup" env QT_QPA_PLATFORM=offscreen IPHONE_BACKUP_DIR="$TMP" python3 -c "
import importlib.util, importlib.machinery, sys, time
s = importlib.util.spec_from_loader('g', importlib.machinery.SourceFileLoader('g', 'iphone-gui'))
g = importlib.util.module_from_spec(s); s.loader.exec_module(g)
from PySide6.QtWidgets import QApplication, QMessageBox
from PySide6.QtCore import QEventLoop
app = QApplication([])
for n in ('information','critical','warning'):
    setattr(QMessageBox, n, staticmethod(lambda *a, **k: None))
w = g.Main()
def spin(ms):
    end = time.time()+ms/1000
    while time.time() < end: app.processEvents(QEventLoop.AllEvents, 50)
spin(500)
for i in range(w.backup_combo.count()):
    if w.backup_combo.itemData(i).endswith('/enc'): w.backup_combo.setCurrentIndex(i)
w.pw_edit.setText('demo'); w.do_open()
for _ in range(50):
    spin(150)
    if w.backup is not None: break
assert w.backup is not None, 'GUI could not open the backup'
w.navigate('CameraRollDomain/Media/DCIM/100APPLE'); spin(300)
assert w.table.rowCount() >= 9, 'file list did not populate'
w.poll.stop(); w.poll.wait(1000)
"
  t "gui WhatsApp tab loads and wipes" env QT_QPA_PLATFORM=offscreen QTWEBENGINE_CHROMIUM_FLAGS=--disable-gpu python3 -c "
import importlib.util, importlib.machinery, glob, os, time
s = importlib.util.spec_from_loader('g', importlib.machinery.SourceFileLoader('g', 'iphone-gui'))
g = importlib.util.module_from_spec(s); s.loader.exec_module(g)
from PySide6.QtWidgets import QApplication, QMessageBox
from PySide6.QtCore import QEventLoop
app = QApplication([])
for n in ('information','critical','warning'):
    setattr(QMessageBox, n, staticmethod(lambda *a, **k: None))
w = g.Main()
w.backup = g.Backup(g.Path('$TMP/enc'), password='demo')
w.load_whatsapp()
end = time.time() + 30
while w.wa_session is None and time.time() < end: app.processEvents(QEventLoop.AllEvents, 50)
assert w.wa_session is not None, 'WhatsApp did not load'
assert len(w.wa_session.accounts) == 2, 'expected two WhatsApp accounts'
tmp = w.wa_session.tmp
assert tmp.is_dir() and any(tmp.rglob('ChatStorage.sqlite')), 'no decrypted db'
w.close_whatsapp()
assert not tmp.exists(), 'decrypted data not wiped'
w.poll.stop(); w.poll.wait(1000)
"
fi

echo
echo "whatsapp viewer"
if python3 tools/whatsapp-selftest.py >"$TMP/wa.log" 2>&1; then
  ok "iphone-whatsapp end-to-end ($(grep -c '^  ok' "$TMP/wa.log") checks)"
else
  bad "iphone-whatsapp end-to-end — see below"; grep -v '^  ok' "$TMP/wa.log"
fi

echo
printf '%d passed, %d failed\n' "$PASS" "$FAIL"
[ "$FAIL" -eq 0 ]
