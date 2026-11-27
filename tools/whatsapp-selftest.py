#!/usr/bin/env python3
"""WhatsApp viewer end-to-end test: build the demo backup, run iphone-whatsapp, drive its API."""

import http.cookiejar
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
work = Path(tempfile.mkdtemp(prefix="wv-test-"))
backup = work / "backup"
subprocess.run([sys.executable, ROOT / "tools/make-demo-backup.py", backup, "--password", "demo"],
               check=True, capture_output=True)
env = {**os.environ, "XDG_CACHE_HOME": str(work / "cache")}
env.pop("IPHONE_BACKUP_PASSWORD", None)
# a folder left by a "crashed" earlier run (dead pid): must be swept at start-up
sys.path.insert(0, str(ROOT))
import walib  # noqa: E402
stale = walib.temp_root() / f"{walib.TMP_PREFIX}999999-stale"
stale.mkdir(exist_ok=True)
(stale / "ChatStorage.sqlite").write_bytes(b"old")
proc = subprocess.Popen([sys.executable, ROOT / "iphone-whatsapp", "-b", backup,
                         "--no-browser"], stdout=subprocess.PIPE, text=True, env=env)
url = None
for line in proc.stdout:
    if m := re.search(r"(http://127\.0\.0\.1:\d+)/\?t=(\S+)", line):
        base, token = m.groups()
        break

jar = http.cookiejar.CookieJar()
op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
fails = 0


def check(name, cond, extra=""):
    global fails
    print(("  ok   " if cond else "  FAIL ") + name + (f"  ({extra})" if extra and not cond else ""))
    fails += not cond


def get(path, raw=False, headers=None):
    req = urllib.request.Request(base + path, headers=headers or {})
    with op.open(req) as r:
        body = r.read()
        return (r.status, dict(r.headers), body) if raw else json.loads(body)


def post(path, obj):
    req = urllib.request.Request(base + path, json.dumps(obj).encode(),
                                 {"Content-Type": "application/json"})
    try:
        with op.open(req) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        return json.loads(e.read())


try:
    # guards
    try:
        urllib.request.urlopen(base + "/api/state")
        check("api refuses requests without the token", False)
    except urllib.error.HTTPError as e:
        check("api refuses requests without the token", e.code == 403)
    try:
        urllib.request.urlopen(urllib.request.Request(base + "/?t=" + token,
                                                      headers={"Host": "evil.example:80"}))
        check("foreign Host header refused", False)
    except urllib.error.HTTPError as e:
        check("foreign Host header refused", e.code == 403)

    st, _, html = get("/?t=" + token, raw=True)
    check("token link opens the page", st == 200 and b"WhatsApp Viewer" in html)
    s = get("/api/state")
    bid = s["backups"][0]["id"]
    check("backup listed as encrypted and locked", s["backups"][0]["encrypted"] and not s["backups"][0]["unlocked"])

    r = post("/api/unlock", {"backup": bid, "password": "wrong"})
    check("wrong password rejected", r.get("error") == "wrong-password", r)
    t = time.time()
    r = post("/api/unlock", {"backup": bid, "password": "demo"})
    check("right password unlocks", r.get("ok"), r)
    accts = r["accounts"]
    check("two WhatsApp accounts found", len(accts) == 2, accts)
    a1, a2 = accts[0]["key"], accts[1]["key"]
    check("main account first, status not counted", a1 == "main" and accts[0]["chats"] == 4, accts[0])
    check("stale temp folder from a dead run swept", not stale.exists())
    tmps = list(walib.temp_root().glob(f"{walib.TMP_PREFIX}{proc.pid}-*"))
    check("decrypted dbs live in one private temp folder", len(tmps) == 1
          and oct(tmps[0].stat().st_mode & 0o777) == "0o700", tmps)
    dbf = next(tmps[0].rglob("ChatStorage.sqlite"))
    check("decrypted db is mode 600", oct(dbf.stat().st_mode & 0o777) == "0o600")
    check("temp folder is in RAM when /dev/shm exists",
          not Path("/dev/shm").is_dir() or str(tmps[0]).startswith("/dev/shm/"))

    q = f"b={bid}&a={a1}"
    chats = get(f"/api/chats?{q}")
    names = [c["name"] for c in chats]
    check("chat list sorted newest first", names[:2] == ["Calcetto del giovedì", "Giulia Ferri"], names)
    check("status broadcast hidden", not any(c["jid"] == "status@broadcast" for c in chats))
    check("archived chat flagged", any(c["archived"] and c["name"] == "Paolo Greco" for c in chats))
    giulia = next(c for c in chats if c["name"] == "Giulia Ferri")
    check("last-message preview type", giulia["previewType"] == "ephemeral", giulia)

    m = get(f"/api/messages?{q}&chat={giulia['id']}")
    types = [x["type"] for x in m["messages"]]
    for want in ("text", "image", "audio", "document", "location", "sticker", "deleted", "video", "contact"):
        check(f"message type {want}", want in types, types)
    calls = [x for x in m["messages"] if x["type"] == "call"]
    check("calls recognised (type 59)", len(calls) == 2 and {c["me"] for c in calls} == {True, False})
    eph = [x for x in m["messages"] if x["type"] == "ephemeral"]
    check("disappearing-timer change reads its duration", [e["seconds"] for e in eph] == [604800, 0], eph)
    check("album header recognised (type 66)", any(x["type"] == "album" for x in m["messages"]))
    vo = [x for x in m["messages"] if x.get("viewOnce")]
    check("view-once photo (type 38)", len(vo) == 1 and vo[0]["type"] == "image" and vo[0]["media"]["has"])
    check("round video message (type 54)", any(x.get("round") and x["type"] == "video" for x in m["messages"]))
    check("unknown type stays 'other' with its number",
          any(x["type"] == "other" and x["rawType"] == 51 for x in m["messages"]))
    img = next(x for x in m["messages"] if x["type"] == "image" and x["media"].get("has"))
    st, hd, body = get(f"/media/{img['id']}?{q}", raw=True)
    check("photo decrypts to a JPEG", st == 200 and body[:3] == b"\xff\xd8\xff" and hd["Content-Type"] == "image/jpeg")
    check("media is never cacheable by the browser", hd.get("Cache-Control") == "no-store", hd.get("Cache-Control"))
    st, hd, body = get(f"/media/{img['id']}?{q}&thumb=1", raw=True)
    check("thumbnail decrypts", st == 200 and body[:3] == b"\xff\xd8\xff")
    vid = next(x for x in m["messages"] if x["type"] == "video")
    st, hd, body = get(f"/media/{vid['id']}?{q}", raw=True, headers={"Range": "bytes=0-99"})
    check("video supports Range", st == 206 and len(body) == 100 and hd["Content-Range"].startswith("bytes 0-99/"))
    au = next(x for x in m["messages"] if x["type"] == "audio")
    st, hd, body = get(f"/media/{au['id']}?{q}", raw=True)
    check("voice note is ogg/opus", body[:4] == b"OggS" and hd["Content-Type"] == "audio/ogg")
    doc = next(x for x in m["messages"] if x["type"] == "document")
    st, hd, body = get(f"/media/{doc['id']}?{q}", raw=True)
    check("pdf served", body.startswith(b"%PDF"))
    missing = [x for x in m["messages"] if x["type"] == "image" and not x["media"].get("has")]
    check("not-downloaded photo flagged, thumb kept", missing and missing[0]["media"].get("thumb"))
    try:
        get(f"/media/{missing[0]['id']}?{q}", raw=True)
        check("missing media is 404", False)
    except urllib.error.HTTPError as e:
        check("missing media is 404", e.code == 404)
    st, hd, body = get(f"/avatar/{giulia['jid'].replace('@', '%40')}?{q}", raw=True)
    from PIL import Image
    import io
    check("avatar picks the full jpg over the thumb", st == 200 and Image.open(io.BytesIO(body)).size == (240, 240))
    check("starred message", any(x["starred"] for x in m["messages"]))

    luca = next(c for c in chats if c["name"] == "Luca Bianchi")
    p1 = get(f"/api/messages?{q}&chat={luca['id']}&n=80")
    check("first page is the newest 80", len(p1["messages"]) == 80 and p1["moreOlder"]
          and p1["messages"][-1]["text"].startswith("#650 "))
    seen = {x["id"] for x in p1["messages"]}
    cur, pages = p1, 1
    while cur["moreOlder"]:
        cur = get(f"/api/messages?{q}&chat={luca['id']}&before={cur['messages'][0]['id']}&n=120")
        seen |= {x["id"] for x in cur["messages"]}
        pages += 1
    check("paging back reaches all 650 without gaps", len(seen) == 650, len(seen))
    check("oldest message is #1", cur["messages"][0]["text"].startswith("#1 "))

    hits = [h for h in get(f"/api/search?{q}&q=%2310") if h["text"].startswith("#10 ")]
    check("global search", len(hits) == 1 and hits[0]["chat"] == luca["id"], hits[:1])
    ar = get(f"/api/messages?{q}&chat={luca['id']}&around={hits[0]['id']}&n=40")
    ids = [x["id"] for x in ar["messages"]]
    check("open around a search hit", hits[0]["id"] in ids and 30 <= len(ids) <= 41, len(ids))
    nx = get(f"/api/messages?{q}&chat={luca['id']}&after={ids[-1]}&n=20")
    check("load newer after a jump", len(nx["messages"]) == 20 and nx["messages"][0]["text"].startswith("#31 "),
          nx["messages"][0]["text"][:6])
    cap = get(f"/api/search?{q}&q=tramonto")
    check("search finds photo captions", len(cap) == 1 and cap[0]["type"] == "image")

    grp = next(c for c in chats if c["kind"] == "group")
    gm = get(f"/api/messages?{q}&chat={grp['id']}")["messages"]
    senders = [x["sender"] for x in gm if not x["me"] and x["type"] != "system"]
    check("group senders resolved from address book", "Marta Conti" in senders and "Paolo Greco" in senders, senders)
    check("unknown member falls back to push name", "~ Ste" in senders, senders)
    check("system event", gm[0]["type"] == "system")

    c2 = get(f"/api/chats?b={bid}&a={a2}")
    check("second account readable", len(c2) == 1 and c2[0]["name"] == "Studio Dentistico", c2)

    # the page itself, in Qt WebEngine (the GUI's engine): no JavaScript errors on any chat
    try:
        import PySide6.QtWebEngineCore  # noqa: F401
        have_engine = True
    except ImportError:
        have_engine = False
    if have_engine:
        frags = [f"a={a1}"] + [f"a={a1}&c={c['id']}" for c in chats] + [f"a={a2}&c={c2[0]['id']}"]
        for lang in ("it", "en"):
            r = subprocess.run([sys.executable, ROOT / "tools/whatsapp-pagecheck.py",
                                f"{base}/?t={token}", lang, *frags],
                               capture_output=True, text=True, timeout=180)
            try:
                res = json.loads(r.stdout.strip().splitlines()[-1])
            except (ValueError, IndexError):
                res = {"errors": [r.stderr[-300:]], "missing": [], "lang": None}
            check(f"page ({lang}) renders every chat without JavaScript errors",
                  not res["errors"] and not res["missing"] and res["lang"] == lang, res)
    else:
        print("  skip page check (Qt WebEngine not installed)")

    try:
        get(f"/static/../walib.py", raw=True)
        check("no path traversal", False)
    except urllib.error.HTTPError as e:
        check("no path traversal", e.code == 404)
finally:
    proc.terminate()
    proc.wait(10)

check("decrypted temp folder deleted on exit", not any(t.exists() for t in tmps), tmps)
check("nothing decrypted left in the backup folder",
      not (backup / "Manifest.decrypted.db").exists())
check("nothing written to ~/.cache", not (work / "cache").exists())

print(f"\n{'all good' if not fails else f'{fails} failed'}")
sys.exit(1 if fails else 0)
