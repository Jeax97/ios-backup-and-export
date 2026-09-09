#!/usr/bin/env python3
"""
Build a synthetic iPhone backup — for tests, screenshots and hacking on the
tools without owning an iPhone. Everything in it is generated; no real data.

    tools/make-demo-backup.py /tmp/demo-backup --password demo
    tools/make-demo-backup.py /tmp/plain-backup --plain

The result is a real iTunes-format backup: same Manifest.plist / Manifest.db /
keybag / per-file AES layout that idevicebackup2 produces, so the tools read it
exactly as they read a genuine one.
"""

import argparse
import hashlib
import os
import plistlib
import shutil
import sqlite3
import struct
import sys
from datetime import datetime, timedelta
from pathlib import Path

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.primitives.keywrap import aes_key_unwrap, aes_key_wrap

PROTECTION_CLASSES = (1, 2, 3, 4, 11)
APPLE_EPOCH = 978307200


# --------------------------------------------------------------------------
# backup writer
# --------------------------------------------------------------------------

class BackupBuilder:
    def __init__(self, out: Path, password=None):
        self.out = out
        self.password = password
        self.entries = []

    def add(self, domain, rel, data, mtime=None):
        self.entries.append((domain, rel, data, mtime or 1757000000))

    # ---- crypto ----
    def _keybag(self):
        salt, dpsl = os.urandom(20), os.urandom(20)
        iters = dpic = 10000
        pw = self.password.encode()
        k1 = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32,
                        salt=dpsl, iterations=dpic).derive(pw)
        kek = PBKDF2HMAC(algorithm=hashes.SHA1(), length=32,
                         salt=salt, iterations=iters).derive(k1)
        self.class_keys = {c: os.urandom(32) for c in PROTECTION_CLASSES}

        def tlv(tag, val):
            if isinstance(val, int):
                val = struct.pack(">I", val)
            return tag.encode() + struct.pack(">I", len(val)) + val

        kb = b"".join([tlv("VERS", 4), tlv("TYPE", 1), tlv("UUID", os.urandom(16)),
                       tlv("HMCK", os.urandom(40)), tlv("WRAP", 0), tlv("SALT", salt),
                       tlv("ITER", iters), tlv("DPWT", 1), tlv("DPIC", dpic),
                       tlv("DPSL", dpsl)])
        for c, ck in self.class_keys.items():
            kb += (tlv("UUID", os.urandom(16)) + tlv("CLAS", c) + tlv("WRAP", 3)
                   + tlv("KTYP", 0) + tlv("WPKY", aes_key_wrap(kek, ck)))
        return kb

    @staticmethod
    def _encrypt(key, data):
        pad = (-len(data)) % 16
        enc = Cipher(algorithms.AES(key), modes.CBC(b"\0" * 16)).encryptor()
        return enc.update(data + b"\0" * pad) + enc.finalize()

    @staticmethod
    def _mbfile(size, rel, domain, wrapped, cls, mtime):
        objs = ["$null",
                {"$class": plistlib.UID(4), "Size": size, "Flags": 4,
                 "LastModified": mtime, "LastStatusChange": mtime, "Birth": mtime,
                 "Mode": 0o100644, "UserID": 501, "GroupID": 501,
                 "InodeNumber": 100000 + size, "ProtectionClass": cls,
                 "EncryptionKey": plistlib.UID(5) if wrapped else plistlib.UID(0),
                 "RelativePath": plistlib.UID(2), "Domain": plistlib.UID(3)},
                rel, domain,
                {"$classname": "MBFile", "$classes": ["MBFile", "NSObject"]},
                {"$class": plistlib.UID(6),
                 "NS.data": struct.pack("<I", cls) + (wrapped or b"")},
                {"$classname": "NSMutableData",
                 "$classes": ["NSMutableData", "NSData", "NSObject"]}]
        return plistlib.dumps({"$version": 100000, "$archiver": "NSKeyedArchiver",
                               "$top": {"root": plistlib.UID(1)}, "$objects": objs},
                              fmt=plistlib.FMT_BINARY)

    # ---- write it out ----
    def write(self):
        shutil.rmtree(self.out, ignore_errors=True)
        self.out.mkdir(parents=True)
        encrypted = bool(self.password)
        keybag = self._keybag() if encrypted else None

        manifest = self.out / "Manifest.build.db"
        con = sqlite3.connect(manifest)
        con.execute("CREATE TABLE Files (fileID TEXT PRIMARY KEY, domain TEXT, "
                    "relativePath TEXT, flags INTEGER, file BLOB)")

        dirs = set()
        for domain, rel, data, mtime in self.entries:
            parts = rel.split("/")
            for i in range(1, len(parts)):
                dirs.add((domain, "/".join(parts[:i])))
            fid = hashlib.sha1(f"{domain}-{rel}".encode()).hexdigest()
            cls = 3 if domain == "CameraRollDomain" else 4
            wrapped = None
            if encrypted:
                fkey = os.urandom(32)
                wrapped = aes_key_wrap(self.class_keys[cls], fkey)
                blob = self._encrypt(fkey, data)
            else:
                blob = data
            sub = self.out / fid[:2]
            sub.mkdir(exist_ok=True)
            (sub / fid).write_bytes(blob)
            con.execute("INSERT OR REPLACE INTO Files VALUES (?,?,?,?,?)",
                        (fid, domain, rel, 1,
                         self._mbfile(len(data), rel, domain, wrapped, cls, mtime)))

        for domain, rel in sorted(dirs):
            fid = hashlib.sha1(f"{domain}-{rel}".encode()).hexdigest()
            con.execute("INSERT OR REPLACE INTO Files VALUES (?,?,?,?,?)",
                        (fid, domain, rel, 2,
                         self._mbfile(0, rel, domain, None, 4, 1757000000)))
        con.commit()
        con.close()

        raw = manifest.read_bytes()
        manifest.unlink()
        meta = {"Version": "10.0", "Date": datetime(2026, 9, 9, 21, 30),
                "IsEncrypted": encrypted, "SystemDomainsVersion": "24.0",
                "WasPasscodeSet": True,
                "Lockdown": {"ProductVersion": "18.2", "ProductType": "iPhone16,1",
                             "DeviceName": "Demo iPhone",
                             "UniqueDeviceID": "00008130-000DEMODEMO001E"}}
        if encrypted:
            mkey = os.urandom(32)
            meta["BackupKeyBag"] = keybag
            meta["ManifestKey"] = struct.pack("<I", 4) + aes_key_wrap(
                self.class_keys[4], mkey)
            (self.out / "Manifest.db").write_bytes(self._encrypt(mkey, raw))
        else:
            (self.out / "Manifest.db").write_bytes(raw)

        plistlib.dump(meta, open(self.out / "Manifest.plist", "wb"),
                      fmt=plistlib.FMT_BINARY)
        plistlib.dump({"Display Name": "Demo iPhone", "Device Name": "Demo iPhone",
                       "Product Version": "18.2", "Product Type": "iPhone16,1",
                       "Serial Number": "DEMOSERIAL01", "IMEI": "000000000000000",
                       "Phone Number": "+00 000 0000000",
                       "Unique Identifier": "00008130000DEMODEMO001E",
                       "Last Backup Date": datetime(2026, 9, 9, 21, 30)},
                      open(self.out / "Info.plist", "wb"), fmt=plistlib.FMT_BINARY)
        plistlib.dump({"IsFullBackup": True, "SnapshotState": "finished",
                       "BackupState": "new", "Version": "3.3"},
                      open(self.out / "Status.plist", "wb"), fmt=plistlib.FMT_BINARY)


# --------------------------------------------------------------------------
# demo content
# --------------------------------------------------------------------------

def photo(caption, seed, size=(1200, 900)):
    """A generated photo, so the preview pane has something real to show."""
    from PIL import Image, ImageDraw, ImageFont
    import colorsys
    w, h = size
    img = Image.new("RGB", size)
    d = ImageDraw.Draw(img)
    hue = (seed * 0.137) % 1.0
    top = tuple(int(c * 255) for c in colorsys.hsv_to_rgb(hue, 0.55, 0.95))
    bot = tuple(int(c * 255) for c in colorsys.hsv_to_rgb((hue + 0.1) % 1, 0.75, 0.45))
    for y in range(h):
        f = y / h
        d.line([(0, y), (w, y)],
               fill=tuple(int(top[i] + (bot[i] - top[i]) * f) for i in range(3)))
    # a simple horizon so it reads as a picture, not a swatch
    d.polygon([(0, h * 0.72), (w * 0.28, h * 0.48), (w * 0.52, h * 0.70),
               (w * 0.74, h * 0.44), (w, h * 0.68), (w, h), (0, h)],
              fill=tuple(int(c * 0.55) for c in bot))
    d.ellipse([w * 0.72, h * 0.10, w * 0.86, h * 0.24],
              fill=(255, 245, 200))
    try:
        font = ImageFont.truetype(
            "/usr/share/fonts/noto/NotoSans-Regular.ttf", 42)
    except Exception:
        font = ImageFont.load_default()
    d.text((40, h - 80), caption, fill=(255, 255, 255), font=font)
    import io
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=88)
    return buf.getvalue()


def sms_db():
    import tempfile
    path = Path(tempfile.mkdtemp()) / "sms.db"
    con = sqlite3.connect(path)
    con.executescript("""
        CREATE TABLE handle (ROWID INTEGER PRIMARY KEY, id TEXT, service TEXT);
        CREATE TABLE chat (ROWID INTEGER PRIMARY KEY, display_name TEXT,
                           chat_identifier TEXT);
        CREATE TABLE message (ROWID INTEGER PRIMARY KEY, date INTEGER,
                              is_from_me INTEGER, text TEXT, attributedBody BLOB,
                              handle_id INTEGER);
        CREATE TABLE chat_message_join (chat_id INTEGER, message_id INTEGER);
    """)
    con.executemany("INSERT INTO handle VALUES (?,?,?)", [
        (1, "+15550100", "iMessage"), (2, "sam@example.com", "iMessage"),
        (3, "+15550142", "SMS")])
    con.executemany("INSERT INTO chat VALUES (?,?,?)", [
        (1, "", "+15550100"), (2, "Weekend trip", "chat55501"),
        (3, "", "+15550142")])

    def attributed(text):
        b = text.encode()
        return (b"\x04\x0bstreamtyped\x81\xe8\x03\x84\x01@\x84\x84\x84"
                b"NSMutableAttributedString\x00\x84\x84\x12NSAttributedString\x00"
                b"\x84\x84\x08NSObject\x00\x85\x92\x84\x84\x84NSString\x01\x94\x84"
                b"\x01+" + bytes([len(b)]) + b + b"\x86\x84\x02iI\x01")

    base = datetime(2026, 9, 5, 18, 0)

    def when(mins):
        return int(((base + timedelta(minutes=mins)).timestamp() - APPLE_EPOCH) * 1e9)

    msgs = [
        (1, when(0), 0, "are we still on for saturday?", None, 1, 1),
        (2, when(3), 1, "yep — picking up the car at 9", None, 1, 1),
        (3, when(7), 0, "perfect, I'll bring coffee", None, 1, 1),
        (4, when(120), 0, None, attributed("map link for the cabin 🏔"), 2, 2),
        (5, when(124), 1, "got it, saved offline", None, 2, 2),
        (6, when(130), 0, "weather says rain sunday, bring boots", None, 2, 2),
        (7, when(400), 0, "Your package was delivered.", None, 3, 3),
    ]
    con.executemany("INSERT INTO message VALUES (?,?,?,?,?,?)",
                    [(m[0], m[1], m[2], m[3], m[4], m[5]) for m in msgs])
    con.executemany("INSERT INTO chat_message_join VALUES (?,?)",
                    [(m[6], m[0]) for m in msgs])
    con.commit()
    con.close()
    return path.read_bytes()


def small_db(tables):
    import tempfile
    path = Path(tempfile.mkdtemp()) / "x.db"
    con = sqlite3.connect(path)
    for ddl, rows in tables:
        con.execute(ddl)
        name = ddl.split()[2]
        if rows:
            con.executemany(
                f"INSERT INTO {name} VALUES ({','.join('?' * len(rows[0]))})", rows)
    con.commit()
    con.close()
    return path.read_bytes()


def populate(b: BackupBuilder):
    captions = ["Harbour, early", "Trailhead", "Kitchen table", "Rooftop",
                "Bookshop window", "Night bus", "Low tide", "Back garden"]
    for i, cap in enumerate(captions, 1):
        b.add("CameraRollDomain", f"Media/DCIM/100APPLE/IMG_{i:04d}.JPG",
              photo(cap, i), 1756000000 + i * 86400)
    b.add("CameraRollDomain", "Media/DCIM/100APPLE/IMG_0009.MOV",
          b"\x00\x00\x00\x20ftypqt  " + os.urandom(400000))
    b.add("CameraRollDomain", "Media/PhotoData/Photos.sqlite", small_db([
        ("CREATE TABLE ZASSET (Z_PK INTEGER, ZFILENAME TEXT, ZDATECREATED REAL)",
         [(i, f"IMG_{i:04d}.JPG", 780000000.0 + i * 86400) for i in range(1, 10)])]))

    b.add("HomeDomain", "Library/SMS/sms.db", sms_db(), 1757000000)
    b.add("HomeDomain", "Library/Notes/notes.sqlite", small_db([
        ("CREATE TABLE ZNOTE (Z_PK INTEGER, ZTITLE TEXT, ZBODY TEXT)",
         [(1, "Packing list", "boots, charger, thermos"),
          (2, "Bike shop", "rear brake pads, chain wax")])]))
    b.add("HomeDomain", "Library/CallHistoryDB/CallHistory.storedata", small_db([
        ("CREATE TABLE ZCALLRECORD (Z_PK INTEGER, ZADDRESS TEXT, ZDURATION REAL)",
         [(1, "+15550100", 184.0), (2, "+15550142", 42.0)])]))
    b.add("HomeDomain", "Library/Preferences/com.apple.springboard.plist",
          plistlib.dumps({"SBIconVisibility": True, "SBShowBatteryPercentage": True},
                         fmt=plistlib.FMT_BINARY))
    b.add("HomeDomain", "Library/Preferences/com.apple.mobiletimer.plist",
          plistlib.dumps({"MTAlarms": ["07:15", "08:00"], "MTSnoozeMinutes": 9},
                         fmt=plistlib.FMT_BINARY))
    b.add("HomeDomain", "Library/Safari/Bookmarks.db", small_db([
        ("CREATE TABLE bookmarks (id INTEGER, title TEXT, url TEXT)",
         [(1, "Weather", "https://example.com/weather"),
          (2, "Train times", "https://example.com/trains")])]))
    b.add("HomeDomain", "Documents/notes/todo.txt",
          b"- renew passport\n- book the ferry\n- return library books\n")

    b.add("AppDomain-net.whatsapp.WhatsApp", "Documents/ChatStorage.sqlite", small_db([
        ("CREATE TABLE ZWAMESSAGE (Z_PK INTEGER, ZTEXT TEXT, ZISFROMME INTEGER)",
         [(1, "see you there", 0), (2, "on my way", 1)])]))
    b.add("AppDomain-net.whatsapp.WhatsApp",
          "Message/Media/15550100@s.whatsapp.net/0/PHOTO-2026-09-05.jpg",
          photo("Shared photo", 21, (900, 700)))
    b.add("AppDomain-com.apple.mobilenotes", "Documents/cache.plist",
          plistlib.dumps({"lastSync": datetime(2026, 9, 8, 7, 0)},
                         fmt=plistlib.FMT_BINARY))
    b.add("AppDomain-com.example.reader", "Library/Preferences/state.plist",
          plistlib.dumps({"lastBook": "The Peregrine", "page": 148},
                         fmt=plistlib.FMT_BINARY))
    b.add("MediaDomain", "Media/Recordings/Voice Memo 3.m4a",
          b"\x00\x00\x00\x20ftypM4A " + os.urandom(180000))
    b.add("MediaDomain", "Media/Books/Purchases/purchases.plist",
          plistlib.dumps({"items": []}, fmt=plistlib.FMT_BINARY))
    b.add("RootDomain", "Library/Caches/locationd/consolidated.db", small_db([
        ("CREATE TABLE CellLocation (MCC INTEGER, MNC INTEGER, Timestamp REAL)",
         [(234, 15, 780000000.0)])]))


def main():
    ap = argparse.ArgumentParser(description="build a synthetic iPhone backup")
    ap.add_argument("out", help="directory to create")
    ap.add_argument("--password", default="demo", help="backup password (default: demo)")
    ap.add_argument("--plain", action="store_true", help="unencrypted backup")
    a = ap.parse_args()

    b = BackupBuilder(Path(a.out).expanduser(), None if a.plain else a.password)
    populate(b)
    b.write()
    n = len(b.entries)
    size = sum(len(e[2]) for e in b.entries)
    print(f"{a.out}: {n} files, {size / 1024 / 1024:.1f} MB, "
          f"{'plain' if a.plain else 'encrypted (password: ' + a.password + ')'}")


if __name__ == "__main__":
    sys.exit(main())
