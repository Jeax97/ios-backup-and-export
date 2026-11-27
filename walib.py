"""
walib - read WhatsApp (iOS) chats out of an iTunes-format iPhone backup.

Part of iphone-toolkit; builds on iphonelib for the backup decryption.

Nothing decrypted is kept: the chat databases are decrypted into a private
temporary folder (in /dev/shm when available, so they never touch the disk)
that is deleted when the session closes, and media files are decrypted in
memory, one at a time, when the viewer asks for them.

WhatsApp's schema is Core Data and changes between app versions, so every
query here checks which columns actually exist instead of assuming them.
"""

import copy
import os
import shutil
import sqlite3
import tempfile
import threading
from collections import OrderedDict
from pathlib import Path

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

from iphonelib import APPLE_EPOCH, Backup, BackupError, discover  # noqa: F401

TMP_PREFIX = "iphone-whatsapp-"
# Where decrypted databases may ever live: never in the backup folder or ~/.cache.
TMP_ROOTS = [Path("/dev/shm"), Path(tempfile.gettempdir())]


def temp_root():
    for r in TMP_ROOTS:
        if r.is_dir() and os.access(r, os.W_OK):
            return r
    return Path(tempfile.gettempdir())


def sweep_stale():
    """Remove temp folders left behind by a session that crashed or was killed."""
    for root in TMP_ROOTS:
        try:
            dirs = list(root.glob(TMP_PREFIX + "*"))
        except OSError:
            continue
        for d in dirs:
            try:
                if d.stat().st_uid != os.getuid():
                    continue
                pid = int(d.name[len(TMP_PREFIX):].split("-")[0])
                os.kill(pid, 0)          # still running: leave it alone
            except ProcessLookupError:
                shutil.rmtree(d, ignore_errors=True)
            except (ValueError, OSError):
                continue

WA_DOMAINS = {
    "AppDomainGroup-group.net.whatsapp.WhatsApp.shared": "WhatsApp",
    "AppDomainGroup-group.net.whatsapp.WhatsAppSMB.shared": "WhatsApp Business",
}
DB_FILES = ("ChatStorage.sqlite", "ChatStorage.sqlite-wal", "ChatStorage.sqlite-shm",
            "ContactsV2.sqlite", "ContactsV2.sqlite-wal", "LID.sqlite", "LID.sqlite-wal")

MIME = {
    "jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png", "webp": "image/webp",
    "gif": "image/gif", "thumb": "image/jpeg", "heic": "image/heic",
    "mp4": "video/mp4", "mov": "video/quicktime", "m4v": "video/mp4", "3gp": "video/3gpp",
    "opus": "audio/ogg", "ogg": "audio/ogg", "m4a": "audio/mp4", "mp3": "audio/mpeg",
    "aac": "audio/aac", "amr": "audio/amr", "wav": "audio/wav", "caf": "audio/x-caf",
    "pdf": "application/pdf", "txt": "text/plain; charset=utf-8",
    "vcf": "text/vcard; charset=utf-8",
}

# ZMESSAGETYPE values in the iOS app. Not documented by WhatsApp; these are
# the ones that are stable across versions. Anything else falls back to its
# text, or to a "not supported" placeholder.
TYPES = {
    0: "text", 1: "image", 2: "video", 3: "audio", 4: "contact", 5: "location",
    6: "system", 7: "link", 8: "document", 10: "system", 11: "gif", 14: "deleted",
    15: "sticker", 28: "ephemeral", 38: "image", 39: "video", 46: "poll",
    54: "video", 59: "call", 66: "album",
}
VIEW_ONCE = {38, 39}
ROUND_VIDEO = {54}


def pb_varint(blob, field):
    """Top-level varint `field` from a protobuf blob, or None."""
    i, n = 0, len(blob or b"")
    try:
        while i < n:
            key = shift = 0
            while True:
                b = blob[i]; i += 1
                key |= (b & 0x7F) << shift; shift += 7
                if b < 0x80:
                    break
            f, wt = key >> 3, key & 7
            if wt == 0:
                v = shift = 0
                while True:
                    b = blob[i]; i += 1
                    v |= (b & 0x7F) << shift; shift += 7
                    if b < 0x80:
                        break
                if f == field:
                    return v
            elif wt == 2:
                ln = shift = 0
                while True:
                    b = blob[i]; i += 1
                    ln |= (b & 0x7F) << shift; shift += 7
                    if b < 0x80:
                        break
                i += ln
            elif wt == 5:
                i += 4
            elif wt == 1:
                i += 8
            else:
                return None
    except IndexError:
        return None
    return None


def mime_for(name):
    return MIME.get(name.rsplit(".", 1)[-1].lower(), "application/octet-stream") \
        if "." in name else "application/octet-stream"


def jid_user(jid):
    return (jid or "").split("@", 1)[0]


# --------------------------------------------------------------------------
# decryption helpers
# --------------------------------------------------------------------------

def decrypt_to_file(backup: Backup, entry, dest: Path, chunk=4 << 20):
    """Stream-decrypt one backup file to disk without holding it in memory."""
    src = backup.blob_path(entry)
    tmp = dest.with_suffix(dest.suffix + ".part")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with open(fd, "wb") as out, open(src, "rb") as f:
        if not backup.encrypted or entry.wkey is None:
            while block := f.read(chunk):
                out.write(block)
        else:
            key = backup._unwrap(entry.pclass, entry.wkey)
            dec = Cipher(algorithms.AES(key), modes.CBC(b"\0" * 16)).decryptor()
            while block := f.read(chunk):
                out.write(dec.update(block))
            out.write(dec.finalize())
            out.truncate(entry.size)
    os.replace(tmp, dest)


class MediaCache:
    """Small in-memory LRU of decrypted media, so video seeking doesn't
    re-decrypt the whole file on every Range request."""

    def __init__(self, limit=400 << 20):
        self.limit, self.size, self.items = limit, 0, OrderedDict()
        self.lock = threading.Lock()

    def get(self, key, load):
        with self.lock:
            if key in self.items:
                self.items.move_to_end(key)
                return self.items[key]
        data = load()
        with self.lock:
            if key not in self.items:
                self.items[key] = data
                self.size += len(data)
                while self.size > self.limit and len(self.items) > 1:
                    _, old = self.items.popitem(last=False)
                    self.size -= len(old)
        return data


# --------------------------------------------------------------------------
# one WhatsApp account inside a backup
# --------------------------------------------------------------------------

class Account:
    def __init__(self, session, domain, prefix, index):
        self.session = session
        self.backup = session.backup
        self.domain = domain
        self.prefix = prefix                      # "" or "data/<uuid>/"
        self.key = prefix.strip("/").split("/")[-1][:8] if prefix else (
            "main" if domain.endswith("WhatsApp.shared") else "business")
        self.app = WA_DOMAINS[domain]
        self.index = index
        self.dir = session.tmp / self.key
        self.db = self.dir / "ChatStorage.sqlite"
        self._names = None
        self._avatars = None
        self._media_paths = {}
        self.lock = threading.Lock()

    # ---- extraction ------------------------------------------------------
    def extract(self):
        self.dir.mkdir(mode=0o700, exist_ok=True)
        entries = {}
        with self.session.mlock:
            for name in DB_FILES:
                e = self.backup.get(f"{self.domain}/{self.prefix}{name}")
                if e is not None and e.flags == 1:
                    entries[name] = e
        if "ChatStorage.sqlite" not in entries:
            raise BackupError(f"no ChatStorage.sqlite in {self.domain}/{self.prefix}")
        for name, e in entries.items():
            decrypt_to_file(self.backup, e, self.dir / name)
        # Our copy is private and writable: fold the WAL in and add the index
        # the viewer's queries need.
        con = sqlite3.connect(self.db)
        try:
            con.execute("PRAGMA journal_mode=DELETE")
            if self._has(con, "ZWAMESSAGE", "ZCHATSESSION"):
                con.execute("CREATE INDEX IF NOT EXISTS wv_msg_chat_date "
                            "ON ZWAMESSAGE(ZCHATSESSION, ZMESSAGEDATE, Z_PK)")
            con.commit()
        finally:
            con.close()

    # ---- db access -------------------------------------------------------
    def connect(self):
        con = sqlite3.connect(f"file:{self.db}?mode=ro", uri=True)
        con.row_factory = sqlite3.Row
        return con

    @staticmethod
    def _cols(con, table):
        return {r[1] for r in con.execute(f"PRAGMA table_info({table})")}

    def _has(self, con, table, col=None):
        cols = self._cols(con, table)
        return bool(cols) and (col is None or col in cols)

    def _schema(self, con):
        if not hasattr(self, "_schema_cache"):
            self._schema_cache = {t: self._cols(con, t) for t in (
                "ZWACHATSESSION", "ZWAMESSAGE", "ZWAMEDIAITEM", "ZWAGROUPMEMBER",
                "ZWAPROFILEPUSHNAME", "ZWAGROUPINFO")}
        return self._schema_cache

    def _c(self, con, table, alias, col):
        return f"{alias}.{col}" if col in self._schema(con)[table] else "NULL"

    # ---- names -----------------------------------------------------------
    def names(self):
        """jid user-part -> display name, from address book, LID map and push names."""
        with self.lock:
            if self._names is not None:
                return self._names
            book, push, lid2pn = {}, {}, {}
            cdb = self.dir / "ContactsV2.sqlite"
            if cdb.exists():
                try:
                    c = sqlite3.connect(f"file:{cdb}?mode=ro", uri=True)
                    cols = self._cols(c, "ZWAADDRESSBOOKCONTACT")
                    name_cols = [x for x in ("ZFULLNAME", "ZGIVENNAME", "ZBUSINESSNAME")
                                 if x in cols]
                    id_cols = [x for x in ("ZWHATSAPPID", "ZLID", "ZPHONENUMBER") if x in cols]
                    if name_cols and id_cols:
                        for r in c.execute(f"SELECT {','.join(id_cols + name_cols)} "
                                           "FROM ZWAADDRESSBOOKCONTACT"):
                            ids, nm = r[:len(id_cols)], next((x for x in r[len(id_cols):] if x), None)
                            if not nm:
                                continue
                            for col, i in zip(id_cols, ids):
                                if not i:
                                    continue
                                u = jid_user(str(i))
                                if col == "ZPHONENUMBER":
                                    u = "".join(ch for ch in u if ch.isdigit())
                                if u:
                                    book.setdefault(u, nm)
                    c.close()
                except sqlite3.Error:
                    pass
            ldb = self.dir / "LID.sqlite"
            if ldb.exists():
                lid2pn = _lid_map(ldb)
            con = self.connect()
            try:
                if self._schema(con)["ZWAPROFILEPUSHNAME"] >= {"ZJID", "ZPUSHNAME"}:
                    for r in con.execute("SELECT ZJID, ZPUSHNAME FROM ZWAPROFILEPUSHNAME"):
                        if r[0] and r[1]:
                            push[jid_user(r[0])] = r[1]
            finally:
                con.close()
            self._names = (book, push, lid2pn)
            return self._names

    def name_for(self, jid, fallback=None):
        if not jid:
            return fallback or ""
        book, push, lid2pn = self.names()
        u = jid_user(jid)
        pn = lid2pn.get(u)
        for k in (u, pn):
            if k and k in book:
                return book[k]
        if fallback:
            return fallback
        for k in (u, pn):
            if k and k in push:
                return "~ " + push[k]
        if jid.endswith("@s.whatsapp.net") or (pn and pn.isdigit()):
            return "+" + (pn or u)
        return u

    # ---- avatars ---------------------------------------------------------
    def avatar_entry(self, jid):
        with self.lock:
            if self._avatars is None:
                best = {}
                like = f"{self.prefix}Media/Profile/%"
                with self.session.mlock:
                    rows = self.backup.con.execute(
                        "SELECT relativePath FROM Files WHERE domain = ? AND flags = 1 "
                        "AND relativePath LIKE ?", (self.domain, like)).fetchall()
                for (rel,) in rows:
                    base = rel.rsplit("/", 1)[-1]
                    stem, _, ext = base.rpartition(".")
                    if ext not in ("jpg", "thumb"):
                        continue
                    user, _, ts = stem.rpartition("-")
                    if not user or not ts.isdigit():
                        user, ts = stem, "0"
                    user = jid_user(user)
                    score = (ext == "jpg", int(ts))
                    if user not in best or score > best[user][0]:
                        best[user] = (score, rel)
                self._avatars = {u: r for u, (_, r) in best.items()}
        rel = self._avatars.get(jid_user(jid))
        return self.backup.get(f"{self.domain}/{rel}") if rel else None

    # ---- queries ---------------------------------------------------------
    def stats(self):
        con = self.connect()
        try:
            r = con.execute("SELECT COUNT(*), MIN(ZMESSAGEDATE), MAX(ZMESSAGEDATE) "
                            "FROM ZWAMESSAGE").fetchone()
            chats = len(self.chats())
        finally:
            con.close()
        to_unix = lambda v: int(v + APPLE_EPOCH) if v else None  # noqa: E731
        return {"messages": r[0], "chats": chats, "first": to_unix(r[1]), "last": to_unix(r[2])}

    def chats(self):
        con = self.connect()
        try:
            c = lambda col: self._c(con, "ZWACHATSESSION", "s", col)  # noqa: E731
            where = []
            if "ZREMOVED" in self._schema(con)["ZWACHATSESSION"]:
                where.append("(s.ZREMOVED IS NULL OR s.ZREMOVED = 0)")
            rows = con.execute(f"""
                SELECT s.Z_PK id, {c('ZCONTACTJID')} jid, {c('ZPARTNERNAME')} name,
                       {c('ZSESSIONTYPE')} stype, {c('ZARCHIVED')} archived,
                       (SELECT COUNT(*) FROM ZWAMESSAGE m WHERE m.ZCHATSESSION = s.Z_PK) n
                FROM ZWACHATSESSION s {'WHERE ' + ' AND '.join(where) if where else ''}
            """).fetchall()
            out = []
            for r in rows:
                jid = r["jid"] or ""
                if not r["n"] or jid == "status@broadcast":
                    continue
                last = con.execute(
                    f"SELECT m.ZMESSAGEDATE d, m.ZTEXT t, m.ZMESSAGETYPE ty, m.ZISFROMME me "
                    f"FROM ZWAMESSAGE m WHERE m.ZCHATSESSION = ? "
                    f"ORDER BY m.ZMESSAGEDATE DESC, m.Z_PK DESC LIMIT 1", (r["id"],)).fetchone()
                kind = ("group" if jid.endswith("@g.us") else
                        "channel" if jid.endswith("@newsletter") else
                        "broadcast" if jid.endswith("@broadcast") else "person")
                out.append({
                    "id": r["id"], "jid": jid, "kind": kind,
                    "name": self.name_for(jid, r["name"]) if kind == "person" else (r["name"] or jid_user(jid)),
                    "archived": bool(r["archived"]), "count": r["n"],
                    "last": int(last["d"] + APPLE_EPOCH) if last and last["d"] else None,
                    "previewType": TYPES.get(last["ty"], "other") if last else "",
                    "previewText": (last["t"] or "")[:120] if last else "",
                    "lastMe": bool(last and last["me"]),
                })
            out.sort(key=lambda x: x["last"] or 0, reverse=True)
            return out
        finally:
            con.close()

    def _msg_select(self, con):
        m = lambda col: self._c(con, "ZWAMESSAGE", "m", col)  # noqa: E731
        mi = lambda col: self._c(con, "ZWAMEDIAITEM", "mi", col)  # noqa: E731
        gm = lambda col: self._c(con, "ZWAGROUPMEMBER", "gm", col)  # noqa: E731
        sch = self._schema(con)
        if "ZMEDIAITEM" in sch["ZWAMESSAGE"]:
            mjoin = "LEFT JOIN ZWAMEDIAITEM mi ON mi.Z_PK = m.ZMEDIAITEM"
        elif "ZMESSAGE" in sch["ZWAMEDIAITEM"]:
            mjoin = "LEFT JOIN ZWAMEDIAITEM mi ON mi.ZMESSAGE = m.Z_PK"
        else:
            mjoin = "LEFT JOIN (SELECT NULL Z_PK) mi ON 0"
        gjoin = ("LEFT JOIN ZWAGROUPMEMBER gm ON gm.Z_PK = m.ZGROUPMEMBER"
                 if "ZGROUPMEMBER" in sch["ZWAMESSAGE"] and sch["ZWAGROUPMEMBER"]
                 else "LEFT JOIN (SELECT NULL Z_PK) gm ON 0")
        return f"""
            SELECT m.Z_PK id, m.ZCHATSESSION chat, m.ZISFROMME me, m.ZMESSAGEDATE d,
                   m.ZTEXT text, m.ZMESSAGETYPE type, {m('ZFROMJID')} fromjid,
                   {m('ZPUSHNAME')} push, {m('ZSTARRED')} starred,
                   {m('ZGROUPEVENTTYPE')} gevent,
                   {mi('ZMEDIALOCALPATH')} path, {mi('ZTHUMBNAILLOCALPATH')} thumb,
                   {mi('ZTITLE')} title, {mi('ZLATITUDE')} lat, {mi('ZLONGITUDE')} lon,
                   {mi('ZFILESIZE')} size, {mi('ZMOVIEDURATION')} dur,
                   {mi('ZVCARDNAME')} vname, {mi('ZVCARDSTRING')} vcard,
                   CASE WHEN m.ZMESSAGETYPE = 28 THEN {mi('ZMETADATA')} END meta,
                   {gm('ZMEMBERJID')} gjid, {gm('ZCONTACTNAME')} gname, {gm('ZFIRSTNAME')} gfirst
            FROM ZWAMESSAGE m {mjoin} {gjoin}
        """

    def _row(self, r, group):
        t = TYPES.get(r["type"], "other")
        sender = sjid = None
        if group and not r["me"]:
            sjid = r["gjid"] or r["fromjid"]
            sender = self.name_for(sjid, r["gname"] or r["gfirst"])
            if sender.startswith("+") and r["push"] and isinstance(r["push"], str):
                sender = f"{sender} ~{r['push']}"
        msg = {"id": r["id"], "me": bool(r["me"]),
               "t": int(r["d"] + APPLE_EPOCH) if r["d"] else None,
               "type": t, "rawType": r["type"], "text": r["text"] or "",
               "sender": sender, "senderJid": sjid, "starred": bool(r["starred"])}
        if t == "system" and r["gevent"] is not None:
            msg["event"] = r["gevent"]
        if t == "ephemeral":
            msg["seconds"] = pb_varint(r["meta"], 36) or 0
        if r["type"] in VIEW_ONCE:
            msg["viewOnce"] = True
        if r["type"] in ROUND_VIDEO:
            msg["round"] = True
        media = {}
        if r["path"]:
            media["name"] = r["path"].rsplit("/", 1)[-1]
            media["mime"] = mime_for(media["name"])
            media["has"] = True
        if r["thumb"]:
            media["thumb"] = True
        for k in ("title", "size", "dur", "vname"):
            if r[k]:
                media[k] = r[k]
        if r["lat"] or r["lon"]:
            media["lat"], media["lon"] = r["lat"], r["lon"]
        if r["vcard"]:
            media["vcard"] = r["vcard"][:4000]
        if media:
            msg["media"] = media
        return msg

    def messages(self, chat, before=None, after=None, around=None, n=80):
        con = self.connect()
        try:
            jid = con.execute(f"SELECT {self._c(con, 'ZWACHATSESSION', 's', 'ZCONTACTJID')} "
                              "FROM ZWACHATSESSION s WHERE Z_PK = ?", (chat,)).fetchone()
            group = bool(jid and jid[0] and jid[0].endswith("@g.us"))
            base = self._msg_select(con) + " WHERE m.ZCHATSESSION = ?"

            def pos(mid):
                r = con.execute("SELECT ZMESSAGEDATE, Z_PK FROM ZWAMESSAGE WHERE Z_PK = ?",
                                (mid,)).fetchone()
                return (r[0] or 0, r[1]) if r else None

            def older(p, limit, inclusive=False):
                op = "<=" if inclusive else "<"
                cond = "" if p is None else \
                    f" AND (m.ZMESSAGEDATE < ? OR (m.ZMESSAGEDATE = ? AND m.Z_PK {op} ?))"
                args = (chat,) if p is None else (chat, p[0], p[0], p[1])
                rows = con.execute(base + cond + " ORDER BY m.ZMESSAGEDATE DESC, m.Z_PK DESC "
                                   f"LIMIT {int(limit)}", args).fetchall()
                return rows[::-1]

            def newer(p, limit):
                rows = con.execute(base + " AND (m.ZMESSAGEDATE > ? OR (m.ZMESSAGEDATE = ? "
                                   "AND m.Z_PK > ?)) ORDER BY m.ZMESSAGEDATE, m.Z_PK "
                                   f"LIMIT {int(limit)}", (chat, p[0], p[0], p[1])).fetchall()
                return rows

            if around and (p := pos(around)):
                rows = older(p, n // 2, inclusive=True) + newer(p, n // 2)
                more_old, more_new = True, True
            elif after and (p := pos(after)):
                rows = newer(p, n)
                more_old, more_new = None, len(rows) == n
            else:
                rows = older(pos(before) if before else None, n)
                more_old, more_new = len(rows) == n, False if not before else None
            return {"group": group, "messages": [self._row(r, group) for r in rows],
                    "moreOlder": more_old, "moreNewer": more_new}
        finally:
            con.close()

    def search(self, q, chat=None, limit=200):
        con = self.connect()
        try:
            like = f"%{q}%"
            title = self._c(con, "ZWAMEDIAITEM", "mi", "ZTITLE")
            sql = self._msg_select(con) + f" WHERE (m.ZTEXT LIKE ? OR {title} LIKE ?)"
            args = [like, like]
            if chat:
                sql += " AND m.ZCHATSESSION = ?"
                args.append(chat)
            sql += f" ORDER BY m.ZMESSAGEDATE DESC LIMIT {int(limit)}"
            rows = con.execute(sql, args).fetchall()
            jids = dict(con.execute(
                f"SELECT Z_PK, {self._c(con, 'ZWACHATSESSION', 's', 'ZCONTACTJID')} "
                "FROM ZWACHATSESSION s").fetchall())
            out = []
            for r in rows:
                g = (jids.get(r["chat"]) or "").endswith("@g.us")
                msg = self._row(r, g)
                msg["chat"] = r["chat"]
                out.append(msg)
            return out
        finally:
            con.close()

    # ---- media -----------------------------------------------------------
    def media_entry(self, mid, thumb=False):
        key = (mid, thumb)
        if key in self._media_paths:
            return self._media_paths[key]
        con = self.connect()
        try:
            col = "ZTHUMBNAILLOCALPATH" if thumb else "ZMEDIALOCALPATH"
            sch = self._schema(con)
            if col not in sch["ZWAMEDIAITEM"]:
                return None
            if "ZMEDIAITEM" in sch["ZWAMESSAGE"]:
                r = con.execute(f"SELECT mi.{col} FROM ZWAMESSAGE m JOIN ZWAMEDIAITEM mi "
                                "ON mi.Z_PK = m.ZMEDIAITEM WHERE m.Z_PK = ?", (mid,)).fetchone()
            else:
                r = con.execute(f"SELECT {col} FROM ZWAMEDIAITEM WHERE ZMESSAGE = ?",
                                (mid,)).fetchone()
        finally:
            con.close()
        entry = None
        if r and r[0]:
            p = r[0].lstrip("/")
            if "/Message/" in "/" + p:
                p = p[p.find("Message/") + len("Message/"):] if "Message/" in p else p
            cands = [f"{self.prefix}Message/{p}", f"{self.prefix}{p}", f"Message/{p}", p]
            with self.session.mlock:
                for c in cands:
                    e = self.backup.get(f"{self.domain}/{c}")
                    if e is not None and e.flags == 1:
                        entry = e
                        break
        self._media_paths[key] = entry
        return entry


def _lid_map(path):
    """Best-effort LID -> phone-number map; the LID.sqlite schema isn't stable."""
    out = {}
    try:
        con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        tables = [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")]
        for t in tables:
            cols = [r[1] for r in con.execute(f"PRAGMA table_info({t})")]
            lid = next((c for c in cols if "LID" in c.upper()), None)
            pn = next((c for c in cols if c != lid and any(
                k in c.upper() for k in ("PHONE", "PNJID", "JID", "PN"))), None)
            if not lid or not pn:
                continue
            for a, b in con.execute(f"SELECT {lid}, {pn} FROM {t}"):
                if a and b:
                    a, b = jid_user(str(a)), jid_user(str(b))
                    if b.isdigit() and a != b:
                        out[a] = b
        con.close()
    except sqlite3.Error:
        pass
    return out


# --------------------------------------------------------------------------
# an unlocked backup
# --------------------------------------------------------------------------

class Session:
    """WhatsApp accounts of one unlocked backup, plus their private temp folder.

    Takes an already unlocked iphonelib.Backup (the GUI shares its own) and
    gives itself a separate manifest connection, so the HTTP threads never
    touch the caller's sqlite handle. close() deletes every decrypted file.
    """

    def __init__(self, backup: Backup):
        self.backup = copy.copy(backup)
        self.backup._tmp = None                 # never delete the caller's temp files
        self.backup.con = sqlite3.connect(f"file:{backup.db_path}?mode=ro", uri=True,
                                          check_same_thread=False)
        self.backup.con.row_factory = sqlite3.Row
        self.owns_backup = False
        self.mlock = threading.Lock()           # the manifest connection is shared
        self.media = MediaCache()
        self.tmp = Path(tempfile.mkdtemp(prefix=f"{TMP_PREFIX}{os.getpid()}-", dir=temp_root()))
        os.chmod(self.tmp, 0o700)
        self.closed = False
        self.accounts = []
        rows = self.backup.con.execute(
            f"SELECT domain, relativePath FROM Files WHERE flags = 1 AND domain IN "
            f"({','.join('?' * len(WA_DOMAINS))}) AND (relativePath = 'ChatStorage.sqlite' "
            f"OR relativePath GLOB 'data/*/ChatStorage.sqlite')", list(WA_DOMAINS)).fetchall()
        rows = sorted(rows, key=lambda r: (r[0] != next(iter(WA_DOMAINS)), r[1].count("/"), r[1]))
        for i, (dom, rel) in enumerate(rows):
            prefix = rel[:-len("ChatStorage.sqlite")]
            self.accounts.append(Account(self, dom, prefix, i))

    @classmethod
    def open(cls, path: Path, password=None):
        """Unlock a backup just for this session; nothing is cached on disk."""
        b = Backup(path, password=password, use_cache=False)
        s = cls(b)
        s.owns_backup, s._own = True, b
        return s

    def prepare(self, progress=None):
        good = []
        for a in self.accounts:
            if progress:
                progress(a.index + 1, len(self.accounts), a.app)
            try:
                a.extract()
                st = a.stats()
            except (BackupError, sqlite3.Error):
                continue
            if st["messages"]:
                a.info = st
                good.append(a)
        self.accounts = good
        return good

    def account(self, key):
        return next((a for a in self.accounts if a.key == key), None)

    def read_media(self, entry):
        return self.media.get(entry.fid, lambda: self.backup.read(entry))

    def close(self):
        if self.closed:
            return
        self.closed = True
        try:
            self.backup.con.close()
        except Exception:
            pass
        shutil.rmtree(self.tmp, ignore_errors=True)
        self.media.items.clear()
        if self.owns_backup:
            self._own.cleanup()
