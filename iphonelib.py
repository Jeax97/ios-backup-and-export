"""
iphonelib - read iTunes-format iPhone backups, encrypted or not.

Shared by iphone-explore (CLI) and iphone-gui. Depends on python3 + cryptography.
"""


import fnmatch
import getpass
import os
import plistlib
import shutil
import sqlite3
import struct
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.primitives.keywrap import InvalidUnwrap, aes_key_unwrap

APPLE_EPOCH = 978307200  # 2001-01-01, Core Data / Apple time base
CONFIG = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "iphone-backup" / "config"
DEFAULT_ROOTS = [
    Path.home() / "Backups" / "iPhone",
    Path.home() / "Library" / "Application Support" / "MobileSync" / "Backup",  # macOS
    Path.home() / ".local" / "share" / "iphone-backups",
]
SECRET_ATTRS = ["service", "iphone-backup"]


class BackupError(Exception):
    """Anything the caller is expected to show the user."""


def die(msg, code=1):
    raise BackupError(msg)


def human(n):
    for unit in ("B", "K", "M", "G", "T"):
        if n < 1024 or unit == "T":
            return f"{n:.0f}{unit}" if unit == "B" else f"{n:.1f}{unit}"
        n /= 1024


def config_roots():
    roots = []
    env = os.environ.get("IPHONE_BACKUP_DIR")
    if env:
        roots.append(Path(env).expanduser())
    if CONFIG.exists():
        for line in CONFIG.read_text().splitlines():
            line = line.strip()
            if line.startswith("BACKUP_DIR="):
                roots.append(Path(line.split("=", 1)[1].strip().strip('"')).expanduser())
    roots.extend(DEFAULT_ROOTS)
    seen, out = set(), []
    for r in roots:
        if r not in seen:
            seen.add(r)
            out.append(r)
    return out


def is_backup(p: Path):
    return (p / "Manifest.plist").exists() and (p / "Info.plist").exists()


def discover():
    found = []
    for root in config_roots():
        if not root.is_dir():
            continue
        if is_backup(root):
            found.append(root)
        for child in sorted(root.iterdir()):
            if child.is_dir() and is_backup(child):
                found.append(child)
    return found


# --------------------------------------------------------------------------
# keybag / crypto
# --------------------------------------------------------------------------

CLASS_NAMES = {
    1: "NSFileProtectionComplete",
    2: "…UnlessOpen",
    3: "…UntilFirstUserAuthentication",
    4: "NSFileProtectionNone",
    5: "NSFileProtectionRecovery",
    6: "…UntilFirstUserAuthentication(6)",
    11: "class11",
}


def parse_keybag(data):
    fields, classes, cur = {}, [], None
    i = 0
    while i + 8 <= len(data):
        tag = data[i:i + 4].decode("ascii", "replace")
        ln = int.from_bytes(data[i + 4:i + 8], "big")
        val = data[i + 8:i + 8 + ln]
        i += 8 + ln
        if tag == "CLAS":
            if cur is not None:
                classes.append(cur)
            cur = {"CLAS": int.from_bytes(val, "big")}
        elif cur is not None and tag in ("WRAP", "KTYP", "WPKY", "PBKY"):
            cur[tag] = int.from_bytes(val, "big") if tag in ("WRAP", "KTYP") else val
        else:
            fields[tag] = val
    if cur is not None:
        classes.append(cur)
    return fields, classes


def pbkdf2(algo, password, salt, iters, length=32):
    return PBKDF2HMAC(algorithm=algo, length=length, salt=salt, iterations=iters).derive(password)


def unlock_keybag(blob, password):
    fields, classes = parse_keybag(blob)
    salt = fields.get("SALT")
    iters = int.from_bytes(fields.get("ITER", b"\0\0\0\0"), "big")
    if not salt or not iters:
        die("backup keybag has no SALT/ITER - unsupported keybag format")
    pw = password.encode("utf-8")
    if "DPSL" in fields and "DPIC" in fields:  # iOS 10.2+
        dpic = int.from_bytes(fields["DPIC"], "big")
        pw = pbkdf2(hashes.SHA256(), pw, fields["DPSL"], dpic, 32)
    key = pbkdf2(hashes.SHA1(), pw, salt, iters, 32)

    class_keys, ok = {}, 0
    for c in classes:
        wpky = c.get("WPKY")
        if not wpky or not (c.get("WRAP", 0) & 2):
            continue
        try:
            class_keys[c["CLAS"]] = aes_key_unwrap(key, wpky)
            ok += 1
        except InvalidUnwrap:
            pass
    if ok == 0:
        die("wrong backup password (no protection class key could be unwrapped)")
    return class_keys


def aes_cbc_decrypt(key, data, iv=b"\x00" * 16):
    dec = Cipher(algorithms.AES(key), modes.CBC(iv)).decryptor()
    return dec.update(data) + dec.finalize()


def nska_unpack(blob):
    """Flatten a one-level NSKeyedArchiver plist (an MBFile record)."""
    pl = plistlib.loads(blob)
    objs = pl["$objects"]
    root = objs[pl["$top"]["root"].data]

    def resolve(v):
        if isinstance(v, plistlib.UID):
            v = objs[v.data]
        if isinstance(v, dict) and "NS.data" in v:
            return v["NS.data"]
        return v

    return {k: resolve(v) for k, v in root.items() if k != "$class"}


# --------------------------------------------------------------------------
# backup object
# --------------------------------------------------------------------------

class Entry:
    __slots__ = ("fid", "domain", "rel", "flags", "size", "mtime", "mode", "pclass", "wkey")

    def __init__(self, fid, domain, rel, flags, meta):
        self.fid, self.domain, self.rel, self.flags = fid, domain, rel, flags
        self.size = int(meta.get("Size", 0) or 0)
        self.mtime = meta.get("LastModified", 0)
        self.mode = meta.get("Mode", 0)
        key = meta.get("EncryptionKey")
        if key and len(key) >= 44:
            self.pclass = struct.unpack("<I", key[:4])[0]
            self.wkey = key[4:]
        else:
            self.pclass, self.wkey = int(meta.get("ProtectionClass", 0) or 0), None

    @property
    def path(self):
        return f"{self.domain}/{self.rel}" if self.rel else self.domain

    @property
    def is_dir(self):
        return self.flags == 2

    @property
    def is_link(self):
        return self.flags == 4


class Backup:
    def __init__(self, path: Path, password=None, use_cache=True):
        self.path = path
        self.meta = plistlib.loads((path / "Manifest.plist").read_bytes())
        try:
            self.info = plistlib.loads((path / "Info.plist").read_bytes())
        except Exception:
            self.info = {}
        self.encrypted = bool(self.meta.get("IsEncrypted"))
        self.class_keys = {}
        self._tmp = None
        if self.encrypted:
            pw = password or get_password(path)
            self.class_keys = unlock_keybag(self.meta["BackupKeyBag"], pw)
        self.db_path = self._open_manifest(use_cache)
        self.con = sqlite3.connect(f"file:{self.db_path}?mode=ro", uri=True,
                                   check_same_thread=False)
        self.con.row_factory = sqlite3.Row

    # ---- properties -----------------------------------------------------
    @property
    def device(self):
        return self.info.get("Display Name") or self.info.get("Device Name") or "unknown device"

    @property
    def when(self):
        d = self.meta.get("Date") or self.info.get("Last Backup Date")
        return d.strftime("%Y-%m-%d %H:%M") if hasattr(d, "strftime") else "?"

    @property
    def ios(self):
        lv = self.meta.get("Lockdown", {})
        return lv.get("ProductVersion") or self.info.get("Product Version", "?")

    # ---- manifest -------------------------------------------------------
    def _open_manifest(self, use_cache):
        src = self.path / "Manifest.db"
        if not src.exists():
            if (self.path / "Manifest.mbdb").exists():
                die("this is a pre-iOS 10 backup (Manifest.mbdb) - not supported")
            die(f"no Manifest.db in {self.path}")
        if not self.encrypted:
            return src
        cache = self.path / "Manifest.decrypted.db"
        if use_cache and cache.exists() and cache.stat().st_mtime >= src.stat().st_mtime:
            return cache
        mk = self.meta.get("ManifestKey")
        if not mk:
            die("encrypted backup without ManifestKey")
        cls = struct.unpack("<I", mk[:4])[0]
        key = self._unwrap(cls, mk[4:])
        plain = aes_cbc_decrypt(key, src.read_bytes())
        target = cache if use_cache else Path(self._tmpdir()) / "Manifest.db"
        with open(os.open(target, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "wb") as f:
            f.write(plain)
        return target

    def _tmpdir(self):
        if self._tmp is None:
            self._tmp = tempfile.mkdtemp(prefix="iphone-explore-")
        return self._tmp

    def _unwrap(self, cls, wrapped):
        ck = self.class_keys.get(cls)
        if ck is None:
            die(f"no class key for protection class {cls}")
        try:
            return aes_key_unwrap(ck, wrapped)
        except InvalidUnwrap:
            die("file key unwrap failed (wrong password?)")

    # ---- queries --------------------------------------------------------
    def query(self, pattern=None, domain=None, files_only=True, limit=None):
        sql = "SELECT fileID, domain, relativePath, flags, file FROM Files"
        where, args = [], []
        if files_only:
            where.append("flags = 1")
        if domain:
            where.append("domain = ?" if "*" not in domain else "domain GLOB ?")
            args.append(domain)
        if pattern and "*" not in pattern and "?" not in pattern:
            where.append("(domain || '/' || relativePath) LIKE ?")
            args.append(f"%{pattern}%")
        if where:
            sql += " WHERE " + " AND ".join(where)
        sql += " ORDER BY domain, relativePath"
        if limit:
            sql += f" LIMIT {int(limit)}"
        glob = pattern if pattern and ("*" in pattern or "?" in pattern) else None
        for r in self.con.execute(sql, args):
            try:
                meta = nska_unpack(r["file"])
            except Exception:
                meta = {}
            e = Entry(r["fileID"], r["domain"], r["relativePath"], r["flags"], meta)
            if glob and not fnmatch.fnmatch(e.path, glob) and not fnmatch.fnmatch(Path(e.rel).name, glob):
                continue
            yield e

    def get(self, path):
        """Look up one entry by 'Domain/relative/path' or by fileID."""
        if "/" in path:
            dom, _, rel = path.partition("/")
            row = self.con.execute(
                "SELECT fileID, domain, relativePath, flags, file FROM Files "
                "WHERE domain = ? AND relativePath = ?", (dom, rel)).fetchone()
        else:
            row = None
        if row is None:
            row = self.con.execute(
                "SELECT fileID, domain, relativePath, flags, file FROM Files WHERE fileID = ?",
                (path,)).fetchone()
        if row is None:
            return None
        return Entry(row["fileID"], row["domain"], row["relativePath"], row["flags"],
                     nska_unpack(row["file"]) if row["file"] else {})

    def blob_path(self, entry):
        p = self.path / entry.fid[:2] / entry.fid
        return p if p.exists() else self.path / entry.fid

    def read(self, entry: Entry) -> bytes:
        src = self.blob_path(entry)
        if not src.exists():
            die(f"blob missing for {entry.path} ({entry.fid})")
        data = src.read_bytes()
        if not self.encrypted or entry.wkey is None:
            return data
        key = self._unwrap(entry.pclass, entry.wkey)
        return aes_cbc_decrypt(key, data)[:entry.size]

    def extract_to(self, entry: Entry, dest: Path):
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(self.read(entry))
        if entry.mtime:
            try:
                os.utime(dest, (entry.mtime, entry.mtime))
            except Exception:
                pass
        return dest

    def children(self, prefix):
        """Immediate children of a 'Domain/sub/path' prefix.

        Returns (name, is_dir, Entry|None) tuples; Entry is None for folders.
        """
        prefix = (prefix or "").strip("/")
        if not prefix:
            return [(r["domain"], True, None) for r in self.con.execute(
                "SELECT DISTINCT domain FROM Files ORDER BY domain")]
        dom, _, sub = prefix.partition("/")
        depth = len([x for x in sub.split("/") if x])
        rows = self.con.execute(
            "SELECT relativePath, flags, file FROM Files WHERE domain = ? ORDER BY relativePath",
            (dom,))
        out, seen = [], set()
        for r in rows:
            rel = r["relativePath"] or ""
            if sub and not (rel == sub or rel.startswith(sub + "/")):
                continue
            parts = [x for x in rel.split("/") if x]
            if len(parts) <= depth:
                continue
            name = parts[depth]
            if name in seen:
                continue
            seen.add(name)
            if len(parts) > depth + 1 or r["flags"] == 2:
                out.append((name, True, None))
            else:
                meta = nska_unpack(r["file"]) if r["file"] else {}
                out.append((name, False, Entry("", dom, rel, r["flags"], meta)))
        out.sort(key=lambda x: (not x[1], x[0].lower()))
        return out

    def cleanup(self):
        if self._tmp:
            shutil.rmtree(self._tmp, ignore_errors=True)


def attributed_text(blob):
    """Pull the message string out of a typedstream attributedBody blob."""
    if not blob:
        return ""
    try:
        idx = blob.find(b"NSString")
        if idx < 0:
            return ""
        p = blob.find(b"+", idx)
        if p < 0:
            return ""
        p += 1
        n = blob[p]
        p += 1
        if n == 0x81:
            n = int.from_bytes(blob[p:p + 2], "little")
            p += 2
        elif n == 0x82:
            n = int.from_bytes(blob[p:p + 4], "little")
            p += 4
        return blob[p:p + n].decode("utf-8", "replace")
    except Exception:
        return ""


# --------------------------------------------------------------------------
# password handling (secret-service when available)
# --------------------------------------------------------------------------

def _secret_tool(*args):
    if not shutil.which("secret-tool"):
        return None
    try:
        return subprocess.run(["secret-tool", *args], capture_output=True, text=True, timeout=15)
    except Exception:
        return None


def get_password(backup: Path):
    pw = os.environ.get("IPHONE_BACKUP_PASSWORD")
    if pw:
        return pw
    r = _secret_tool("lookup", *SECRET_ATTRS, "backup", backup.name)
    if r and r.returncode == 0 and r.stdout:
        return r.stdout.rstrip("\n")
    if not sys.stdin.isatty():
        die("backup is encrypted; set IPHONE_BACKUP_PASSWORD or run in a terminal")
    return getpass.getpass(f"Backup password for {backup.name}: ")


def remember_password(backup: Path, pw):
    if not shutil.which("secret-tool"):
        print("note: secret-tool not installed (libsecret) - password not saved", file=sys.stderr)
        return
    subprocess.run(["secret-tool", "store", "--label", f"iPhone backup {backup.name}",
                    *SECRET_ATTRS, "backup", backup.name], input=pw, text=True, check=False)


