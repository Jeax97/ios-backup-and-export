#!/usr/bin/env python3
"""
Synthetic WhatsApp content for the demo backup: two accounts, a group, a long
chat and every message type the viewer knows. Every name, number and message
is invented. tools/make-demo-backup.py calls populate(); run on its own it
builds a backup with only WhatsApp in it:

    tools/whatsapp_demo.py /tmp/wa-demo [password]
"""

import importlib.util
import io
import os
import random
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("mkdemo", HERE / "make-demo-backup.py")
mkdemo = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mkdemo)

APPLE_EPOCH = 978307200
DOMAIN = "AppDomainGroup-group.net.whatsapp.WhatsApp.shared"
random.seed(7)


def apple(dt):
    return dt.timestamp() - APPLE_EPOCH


def ffmpeg(args, ext):
    if not shutil.which("ffmpeg"):
        return os.urandom(4000)
    out = Path(tempfile.mkdtemp()) / f"x.{ext}"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", *args, str(out)], check=True)
    return out.read_bytes()


def voice(seconds, freq):
    return ffmpeg(["-f", "lavfi", "-i", f"sine=frequency={freq}:duration={seconds}",
                   "-c:a", "libopus", "-b:a", "24k", "-f", "ogg"], "opus")


def clip():
    return ffmpeg(["-f", "lavfi", "-i", "testsrc2=size=480x270:rate=24:duration=3",
                   "-pix_fmt", "yuv420p", "-c:v", "libx264", "-movflags", "+faststart"], "mp4")


def sticker():
    from PIL import Image, ImageDraw
    img = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse([20, 20, 236, 236], fill=(255, 205, 60, 255))
    d.ellipse([80, 90, 105, 120], fill=(60, 40, 20, 255))
    d.ellipse([150, 90, 175, 120], fill=(60, 40, 20, 255))
    d.arc([70, 110, 186, 190], 20, 160, fill=(60, 40, 20, 255), width=9)
    buf = io.BytesIO()
    img.save(buf, "WEBP")
    return buf.getvalue()


def face(seed):
    from PIL import Image, ImageDraw
    import colorsys
    r, g, b = (int(c * 255) for c in colorsys.hsv_to_rgb((seed * .17) % 1, .45, .85))
    img = Image.new("RGB", (240, 240), (r, g, b))
    d = ImageDraw.Draw(img)
    d.ellipse([75, 45, 165, 135], fill=(250, 235, 220))
    d.ellipse([40, 140, 200, 300], fill=(250, 235, 220))
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=85)
    return buf.getvalue()


def thumb(jpeg):
    from PIL import Image
    img = Image.open(io.BytesIO(jpeg))
    img.thumbnail((200, 200))
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=60)
    return buf.getvalue()


PDF = (b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj 2 0 obj<</Type/Pages/Kids[3 0 R]"
       b"/Count 1>>endobj 3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 300 144]>>endobj\n"
       b"trailer<</Root 1 0 R>>\n%%EOF\n")

SCHEMA = """
CREATE TABLE ZWACHATSESSION (Z_PK INTEGER PRIMARY KEY, Z_ENT INTEGER, ZARCHIVED INTEGER,
  ZREMOVED INTEGER, ZSESSIONTYPE INTEGER, ZMESSAGECOUNTER INTEGER, ZLASTMESSAGEDATE TIMESTAMP,
  ZCONTACTJID VARCHAR, ZPARTNERNAME VARCHAR, ZLASTMESSAGETEXT VARCHAR, ZGROUPINFO INTEGER);
CREATE TABLE ZWAMESSAGE (Z_PK INTEGER PRIMARY KEY, Z_ENT INTEGER, ZCHATSESSION INTEGER,
  ZGROUPMEMBER INTEGER, ZMEDIAITEM INTEGER, ZISFROMME INTEGER, ZMESSAGETYPE INTEGER,
  ZGROUPEVENTTYPE INTEGER, ZSTARRED INTEGER, ZMESSAGESTATUS INTEGER, ZSORT INTEGER,
  ZMESSAGEDATE TIMESTAMP, ZSENTDATE TIMESTAMP, ZFROMJID VARCHAR, ZTOJID VARCHAR,
  ZPUSHNAME VARCHAR, ZSTANZAID VARCHAR, ZTEXT VARCHAR);
CREATE INDEX ZWAMESSAGE_ZCHATSESSION_INDEX ON ZWAMESSAGE (ZCHATSESSION);
CREATE TABLE ZWAMEDIAITEM (Z_PK INTEGER PRIMARY KEY, Z_ENT INTEGER, ZMESSAGE INTEGER,
  ZFILESIZE INTEGER, ZMOVIEDURATION INTEGER, ZLATITUDE FLOAT, ZLONGITUDE FLOAT,
  ZMEDIALOCALPATH VARCHAR, ZTHUMBNAILLOCALPATH VARCHAR, ZTITLE VARCHAR, ZVCARDNAME VARCHAR,
  ZVCARDSTRING VARCHAR, ZMEDIAURL VARCHAR, ZMETADATA BLOB);
CREATE TABLE ZWAGROUPMEMBER (Z_PK INTEGER PRIMARY KEY, Z_ENT INTEGER, ZCHATSESSION INTEGER,
  ZISADMIN INTEGER, ZCONTACTNAME VARCHAR, ZFIRSTNAME VARCHAR, ZMEMBERJID VARCHAR);
CREATE TABLE ZWAPROFILEPUSHNAME (Z_PK INTEGER PRIMARY KEY, ZJID VARCHAR, ZPUSHNAME VARCHAR);
"""


class Chats:
    def __init__(self, prefix):
        self.prefix = prefix
        self.path = Path(tempfile.mkdtemp()) / "ChatStorage.sqlite"
        self.con = sqlite3.connect(self.path)
        self.con.executescript(SCHEMA)
        self.files = []
        self.pk = {"s": 0, "m": 0, "mi": 0, "gm": 0}

    def _id(self, k):
        self.pk[k] += 1
        return self.pk[k]

    def chat(self, jid, name, archived=0):
        sid = self._id("s")
        self.con.execute("INSERT INTO ZWACHATSESSION (Z_PK, ZCONTACTJID, ZPARTNERNAME, ZARCHIVED, "
                         "ZREMOVED, ZSESSIONTYPE) VALUES (?,?,?,?,0,?)",
                         (sid, jid, name, archived, 1 if jid.endswith("@g.us") else 0))
        return sid

    def member(self, sid, jid, name):
        gid = self._id("gm")
        self.con.execute("INSERT INTO ZWAGROUPMEMBER (Z_PK, ZCHATSESSION, ZMEMBERJID, ZCONTACTNAME) "
                         "VALUES (?,?,?,?)", (gid, sid, jid, name))
        return gid

    def msg(self, sid, when, text=None, me=False, mtype=0, member=None, fromjid=None,
            star=0, push=None, media=None):
        mid = self._id("m")
        mi = None
        if media:
            mi = self._id("mi")
            path = thumbp = None
            jid = self.con.execute("SELECT ZCONTACTJID FROM ZWACHATSESSION WHERE Z_PK=?",
                                   (sid,)).fetchone()[0]
            if media.get("data") is not None:
                u = f"{random.getrandbits(64):016x}"
                path = f"Media/{jid}/{u[0]}/{u[1]}/{u}.{media['ext']}"
                self.files.append((f"{self.prefix}Message/{path}", media["data"]))
            if media.get("thumb") is not None:
                u = f"{random.getrandbits(64):016x}"
                thumbp = f"Media/{jid}/{u[0]}/{u[1]}/{u}.thumb"
                self.files.append((f"{self.prefix}Message/{thumbp}", media["thumb"]))
            self.con.execute(
                "INSERT INTO ZWAMEDIAITEM (Z_PK, ZMESSAGE, ZMEDIALOCALPATH, ZTHUMBNAILLOCALPATH, "
                "ZTITLE, ZFILESIZE, ZMOVIEDURATION, ZLATITUDE, ZLONGITUDE, ZVCARDNAME, ZVCARDSTRING, "
                "ZMETADATA) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                (mi, mid, path, thumbp, media.get("title"),
                 len(media["data"]) if media.get("data") else None, media.get("dur"),
                 media.get("lat"), media.get("lon"), media.get("vname"), media.get("vcard"),
                 media.get("meta")))
        self.con.execute(
            "INSERT INTO ZWAMESSAGE (Z_PK, ZCHATSESSION, ZGROUPMEMBER, ZMEDIAITEM, ZISFROMME, "
            "ZMESSAGETYPE, ZSTARRED, ZMESSAGEDATE, ZFROMJID, ZPUSHNAME, ZTEXT) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (mid, sid, member, mi, int(me), mtype, star, apple(when), fromjid, push, text))
        return mid

    def done(self):
        self.con.commit()
        self.con.close()
        return self.path.read_bytes()


def contacts_db(people):
    path = Path(tempfile.mkdtemp()) / "ContactsV2.sqlite"
    con = sqlite3.connect(path)
    con.execute("CREATE TABLE ZWAADDRESSBOOKCONTACT (Z_PK INTEGER PRIMARY KEY, ZFULLNAME VARCHAR, "
                "ZGIVENNAME VARCHAR, ZPHONENUMBER VARCHAR, ZWHATSAPPID VARCHAR, ZLID VARCHAR)")
    for i, (num, name, lid) in enumerate(people, 1):
        con.execute("INSERT INTO ZWAADDRESSBOOKCONTACT VALUES (?,?,?,?,?,?)",
                    (i, name, name.split()[0], "+" + num, f"{num}@s.whatsapp.net",
                     f"{lid}@lid" if lid else None))
    con.commit()
    con.close()
    return path.read_bytes()


def account_one(b):
    """The main account: a few people, a group, every message type."""
    c = Chats("")
    t0 = datetime(2026, 8, 20, 9, 12)
    people = [("390000000101", "Giulia Ferri", "70000000000101"),
              ("390000000102", "Luca Bianchi", None),
              ("390000000103", "Marta Conti", "70000000000103"),
              ("390000000104", "Paolo Greco", None)]
    J = {n.split()[0]: f"{num}@s.whatsapp.net" for num, n, _ in people}

    g = c.chat(J["Giulia"], "Giulia Ferri")
    photo1 = mkdemo.photo("Spiaggia, mattina", 3)
    seq = [
        (0, "Ciao! Sei arrivato?", False, 0, None),
        (2, "Sì, appena sceso dal treno 🚆", True, 0, None),
        (3, "Perfetto, ti aspetto al bar della piazza", False, 0, None),
        (60 * 26, "Guarda che posto ieri", False, 1, {"data": photo1, "thumb": thumb(photo1),
                                                     "ext": "jpg", "title": "Ieri al tramonto"}),
        (60 * 26 + 1, "*Bellissimo*, la prossima volta vengo anche io", True, 0, None),
        (60 * 26 + 2, None, False, 3, {"data": voice(6, 330), "ext": "opus", "dur": 6}),
        (60 * 26 + 5, None, True, 3, {"data": voice(3, 440), "ext": "opus", "dur": 3}),
        (60 * 50, "Ti mando il biglietto", False, 0, None),
        (60 * 50 + 1, None, False, 8, {"data": PDF, "ext": "pdf", "title": "Biglietto_treno.pdf"}),
        (60 * 50 + 3, None, False, 5, {"lat": 44.4056, "lon": 8.9463, "title": "Stazione"}),
        (60 * 50 + 4, "Grazie! Vedi https://example.com/orari per gli orari", True, 0, None),
        (60 * 50 + 6, None, False, 15, {"data": sticker(), "ext": "webp"}),
        (60 * 50 + 7, None, True, 14, None),
        (60 * 74, None, False, 2, {"data": clip(), "thumb": thumb(mkdemo.photo("video", 9, (480, 270))),
                                   "ext": "mp4", "dur": 3, "title": "Il concerto"}),
        (60 * 74 + 2, None, False, 1, {"thumb": thumb(mkdemo.photo("non scaricata", 11)),
                                       "title": "Questa non è stata scaricata"}),
        (60 * 74 + 3, None, True, 4, {"vname": "Idraulico Rossi",
                                      "vcard": "BEGIN:VCARD\nFN:Idraulico Rossi\nTEL;type=CELL:+39 000 000 0199\nEND:VCARD"}),
    ]
    shot = mkdemo.photo("una volta", 13)
    seq += [
        (60 * 80, None, False, 59, {"meta": b"\x08\x01"}),
        (60 * 81, None, True, 59, {"meta": b"\x08\x01"}),
        (60 * 82, None, True, 28, {"meta": b"\xa0\x02" + bytes([0x80, 0xf5, 0x24])}),   # field 36 = 604800
        (60 * 83, None, True, 66, {"meta": b""}),
        (60 * 83, None, True, 1, {"data": photo1, "ext": "jpg"}),
        (60 * 84, None, False, 38, {"data": shot, "ext": "jpg"}),
        (60 * 85, None, False, 54, {"data": clip(), "ext": "mp4", "dur": 3}),
        (60 * 86, None, True, 51, {"meta": b"\x01"}),
        (60 * 87, None, False, 28, {"meta": b"\xa0\x02\x00"}),
    ]
    for mins, text, me, mt, media in seq:
        c.msg(g, t0 + timedelta(minutes=mins), text, me, mt, media=media,
              star=1 if text and "biglietto" in text else 0)

    l_ = c.chat(J["Luca"], "Luca Bianchi")
    words = ("allora domani passo da te verso le sei porto le chiavi e il cavo, ricordati la "
             "bici e il libro di cui parlavamo, poi andiamo a mangiare qualcosa").split()
    t = datetime(2026, 3, 1, 8, 0)
    for i in range(650):   # long chat, for scrolling and pagination
        t += timedelta(minutes=random.choice([1, 2, 5, 30, 240, 900]))
        c.msg(l_, t, f"#{i + 1} " + " ".join(random.sample(words, random.randint(3, 12))),
              me=random.random() < .45)

    grp = c.chat("120363000000000001@g.us", "Calcetto del giovedì")
    gm = {k: c.member(grp, J[k], None) for k in ("Giulia", "Marta", "Paolo")}
    lid_member = c.member(grp, "70000000000999@lid", None)
    c.con.execute("INSERT INTO ZWAPROFILEPUSHNAME (ZJID, ZPUSHNAME) VALUES (?,?)",
                  ("70000000000999@lid", "Ste"))
    t = datetime(2026, 9, 3, 18, 0)
    c.msg(grp, t, "Paolo ha creato il gruppo", mtype=6)
    for who, text in [("Paolo", "Chi c'è giovedì?"), ("Marta", "Io ci sono"),
                      (None, "Presente"), ("Giulia", "Io arrivo alle 21:15"),
                      ("Giulia", "Porto il pallone nuovo"), ("lid", "Ci sono anche io, ciao a tutti"),
                      ("Paolo", "Siamo in 5, ne manca uno")]:
        t += timedelta(minutes=random.randint(1, 20))
        if who is None:
            c.msg(grp, t, text, me=True)
        elif who == "lid":
            c.msg(grp, t, text, member=lid_member, push="Ste")
        else:
            c.msg(grp, t, text, member=gm[who], fromjid=J[who])

    arch = c.chat(J["Paolo"], "Paolo Greco", archived=1)
    c.msg(arch, datetime(2025, 12, 24, 10, 0), "Buon Natale! 🎄")
    c.msg(arch, datetime(2025, 12, 24, 10, 5), "Auguri anche a te!", me=True)

    st = c.chat("status@broadcast", None)
    c.msg(st, datetime(2026, 9, 1), "ignored")  # make sure status never shows up as a chat

    for path, data in c.files:
        b.add(DOMAIN, path, data)
    b.add(DOMAIN, "ChatStorage.sqlite", c.done())
    b.add(DOMAIN, "ContactsV2.sqlite", contacts_db(people))
    b.add(DOMAIN, f"Media/Profile/{J['Giulia'].split('@')[0]}-1756000000.thumb", thumb(face(1)))
    b.add(DOMAIN, f"Media/Profile/{J['Giulia'].split('@')[0]}-1757000000.jpg", face(1))
    b.add(DOMAIN, "Media/Profile/120363000000000001-1757000000.jpg", face(5))


def account_two(b):
    """A second account stored under data/<uuid>/, like WhatsApp multi-account."""
    prefix = "data/00000000-DEMO-4000-8000-000000000002/"
    c = Chats(prefix)
    s = c.chat("390000000201@s.whatsapp.net", "Studio Dentistico")
    c.msg(s, datetime(2026, 7, 2, 9, 0), "Le ricordiamo l'appuntamento di domani alle 10:30.")
    c.msg(s, datetime(2026, 7, 2, 9, 40), "Confermo, grazie", me=True)
    for path, data in c.files:
        b.add(DOMAIN, path, data)
    b.add(DOMAIN, prefix + "ChatStorage.sqlite", c.done())
    b.add(DOMAIN, prefix + "ContactsV2.sqlite",
          contacts_db([("390000000201", "Studio Dentistico", None)]))


def populate(b):
    account_one(b)
    account_two(b)


def main():
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/wa-demo").expanduser()
    pw = sys.argv[2] if len(sys.argv) > 2 else "demo"
    b = mkdemo.BackupBuilder(out, pw)
    populate(b)
    b.write()
    print(f"{out}: {len(b.entries)} files, password: {pw}")


if __name__ == "__main__":
    main()
