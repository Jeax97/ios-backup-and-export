#!/usr/bin/env python3
"""
Render the README screenshots from a demo backup, headless.

    tools/make-screenshots.py [--out docs] [--backup /tmp/demo-backup]

Builds a demo backup if one isn't given, drives the real GUI offscreen with the
Breeze style, and writes docs/screenshot-*.png. Everything shown is generated
data from tools/make-demo-backup.py.
"""

import argparse
import importlib.machinery
import importlib.util
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load_gui():
    sys.path.insert(0, str(ROOT))
    spec = importlib.util.spec_from_loader(
        "iphone_gui", importlib.machinery.SourceFileLoader(
            "iphone_gui", str(ROOT / "iphone-gui")))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "docs"))
    ap.add_argument("--backup")
    ap.add_argument("--password", default="demo")
    a = ap.parse_args()

    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)

    backup = a.backup
    if not backup:
        backup = str(Path(tempfile.mkdtemp(prefix="demo-backup-")) / "backup")
        subprocess.run([sys.executable, str(ROOT / "tools/make-demo-backup.py"),
                        backup, "--password", a.password], check=True)

    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    os.environ["IPHONE_BACKUP_DIR"] = str(Path(backup).parent)
    gui = load_gui()

    from PySide6.QtCore import QEventLoop
    from PySide6.QtWidgets import QApplication, QMessageBox

    app = QApplication(sys.argv[:1] + ["-style", "Breeze"])
    for name in ("information", "critical", "warning"):   # never block offscreen
        setattr(QMessageBox, name, staticmethod(lambda *args, **kw: None))

    w = gui.Main()
    w.resize(1180, 800)
    w.show()
    tabs = w.centralWidget()

    def spin(ms=400):
        end = time.time() + ms / 1000
        while time.time() < end:
            app.processEvents(QEventLoop.AllEvents, 50)

    def wait_for(cond, timeout=8):
        end = time.time() + timeout
        while time.time() < end:
            spin(120)
            if cond():
                return True
        return False

    spin(600)

    # --- device tab: show what a running backup looks like ---
    w.on_device({"udids": ["00008130000DEMODEMO001E"], "name": "Demo iPhone",
                 "ios": "18.2", "model": "iPhone16,1", "serial": "DEMOSERIAL01",
                 "capacity": "255852953600", "paired": True,
                 "encrypt": "true"})
    w.dir_edit.setText(str(Path.home() / "Backups" / "iPhone"))
    w.log.setPlainText(
        "$ idevicebackup2 -u 00008130000DEMODEMO001E backup --full "
        "~/Backups/iPhone\n"
        'Started "com.apple.mobilebackup2" service on port 49341.\n'
        "Negotiated Protocol Version 2.1\n"
        "Starting backup...\n"
        "Backup will be encrypted.\n"
        "Requesting backup from device...\n"
        "Full backup mode.\n"
        "[  63%] Backing up\n"
        "Sending 'Media/DCIM/100APPLE/IMG_0006.JPG' (36.3 KB)\n"
        "Sending 'Library/SMS/sms.db' (28.0 KB)")
    w.bar.setValue(63)
    w.status.showMessage("Backing up — keep the phone unlocked and connected")
    tabs.setCurrentIndex(0)
    spin(400)
    w.grab().save(str(out / "screenshot-device.png"))

    # --- explorer tab: a photo selected, preview showing ---
    for i in range(w.backup_combo.count()):
        if Path(w.backup_combo.itemData(i)) == Path(backup):
            w.backup_combo.setCurrentIndex(i)
    tabs.setCurrentIndex(1)
    w.pw_edit.setText(a.password)
    w.do_open()
    if not wait_for(lambda: w.backup is not None):
        sys.exit("could not open the demo backup")
    for i in range(w.tree.topLevelItemCount()):
        if w.tree.topLevelItem(i).text(0) == "CameraRollDomain":
            w.tree.topLevelItem(i).setExpanded(True)
    w.navigate("CameraRollDomain/Media/DCIM/100APPLE")
    spin(300)
    w.table.selectRow(2)
    spin(700)
    w.grab().save(str(out / "screenshot-explore.png"))

    # --- messages tab ---
    w.load_messages()
    if wait_for(lambda: w.chats.count() > 0):
        for i in range(w.chats.count()):
            if "Weekend trip" in w.chats.item(i).text():
                w.chats.setCurrentRow(i)
        spin(500)
    tabs.setCurrentIndex(2)
    spin(400)
    w.grab().save(str(out / "screenshot-messages.png"))

    w.poll.stop()
    w.poll.wait(1500)
    for f in sorted(out.glob("screenshot-*.png")):
        print(f"{f}  ({f.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
