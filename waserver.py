"""
waserver - the local web server behind the WhatsApp viewer.

Used by both iphone-whatsapp (opens your browser) and iphone-gui (shows the
page in its WhatsApp tab). Listens on 127.0.0.1 only and answers nothing
without the random per-run token, which the page receives as a cookie.
"""

import json
import mimetypes
import os
import re
import secrets
import sys
import threading
from http import cookies
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote, urlparse

from iphonelib import BackupError
from walib import Session, mime_for

_here = Path(__file__).resolve().parent
WEB = next((p for p in (_here / "whatsapp-web", _here / "whatsapp") if p.is_dir()), _here / "whatsapp-web")


def backup_info(p: Path):
    import plistlib
    try:
        meta = plistlib.loads((p / "Manifest.plist").read_bytes())
        info = plistlib.loads((p / "Info.plist").read_bytes())
    except Exception:
        return None
    d = meta.get("Date") or info.get("Last Backup Date")
    return {"id": p.name, "path": str(p),
            "device": info.get("Display Name") or info.get("Device Name") or "iPhone",
            "date": d.isoformat() if hasattr(d, "isoformat") else "",
            "ios": meta.get("Lockdown", {}).get("ProductVersion", ""),
            "encrypted": bool(meta.get("IsEncrypted"))}


class Viewer:
    """State shared by the request threads: known backups and open sessions."""

    def __init__(self, backups=(), on_unlock=None):
        self.token = secrets.token_urlsafe(24)
        self.backups = [b for b in backups if b]
        self.sessions = {}
        self.progress = {}
        self.lock = threading.Lock()
        self.on_unlock = on_unlock        # callback(path, password) -> Session, or None
        self.httpd = None

    # ---- sessions --------------------------------------------------------
    def add_session(self, info, session):
        with self.lock:
            if not any(b["id"] == info["id"] for b in self.backups):
                self.backups.append(info)
            old = self.sessions.pop(info["id"], None)
            self.sessions[info["id"]] = session
        if old and old is not session:
            old.close()

    def unlock(self, bid, password, remember=False):
        b = next((x for x in self.backups if x["id"] == bid), None)
        if not b:
            raise BackupError("backup not found")
        if not self.on_unlock:
            raise BackupError("locked")
        self.progress[bid] = ("password", 0, 0)
        try:
            s = self.on_unlock(Path(b["path"]), password if b["encrypted"] else None, remember)
        except BackupError as e:
            self.progress.pop(bid, None)
            if "wrong backup password" in str(e) or "unwrap failed" in str(e):
                raise BackupError("wrong-password")
            raise
        try:
            s.prepare(lambda i, n, app: self.progress.__setitem__(bid, ("decrypt", i, n)))
        finally:
            self.progress.pop(bid, None)
        self.add_session(b, s)
        return s

    def close(self):
        with self.lock:
            sessions, self.sessions = list(self.sessions.values()), {}
        for s in sessions:
            s.close()
        if self.httpd:
            self.httpd.shutdown()
            self.httpd.server_close()
            self.httpd = None

    # ---- server ----------------------------------------------------------
    def start(self, port=0):
        """Serve in a background thread; returns the URL to open."""
        self.httpd = ThreadingHTTPServer(("127.0.0.1", port), Handler)
        self.httpd.daemon_threads = True
        self.httpd.viewer = self
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        return self.url

    @property
    def url(self):
        return f"http://127.0.0.1:{self.httpd.server_address[1]}/?t={self.token}"


def accounts_json(s):
    return [{"key": a.key, "app": a.app, "index": a.index, **a.info} for a in s.accounts]


class Handler(BaseHTTPRequestHandler):
    server_version = "iphone-whatsapp"
    protocol_version = "HTTP/1.1"

    @property
    def v(self) -> Viewer:
        return self.server.viewer

    def log_message(self, fmt, *args):
        if os.environ.get("WV_DEBUG"):
            sys.stderr.write("%s\n" % (fmt % args))

    # ---- guards ----------------------------------------------------------
    def _host_ok(self):
        host = (self.headers.get("Host") or "").lower()
        port = self.server.server_address[1]
        return host in (f"127.0.0.1:{port}", f"localhost:{port}")

    def _authed(self):
        c = cookies.SimpleCookie(self.headers.get("Cookie") or "")
        return "wv" in c and secrets.compare_digest(c["wv"].value, self.v.token)

    # ---- responses -------------------------------------------------------
    def _send(self, code, body=b"", ctype="text/plain; charset=utf-8", headers=None):
        if isinstance(body, str):
            body = body.encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        for k, val in (headers or {}).items():
            self.send_header(k, val)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _json(self, obj, code=200):
        self._send(code, json.dumps(obj, ensure_ascii=False), "application/json; charset=utf-8")

    def _err(self, msg, code=400):
        self._json({"error": msg}, code)

    def _blob(self, data, mime, name=None):
        """Serve bytes with Range support (needed for video/audio seeking)."""
        size = len(data)
        # no-store: decrypted media must never land in the browser's disk cache
        headers = {"Accept-Ranges": "bytes", "Cache-Control": "no-store"}
        if name and not mime.startswith(("image/", "video/", "audio/", "application/pdf")):
            headers["Content-Disposition"] = f"attachment; filename*=UTF-8''{quote(name)}"
        m = re.match(r"bytes=(\d*)-(\d*)$", self.headers.get("Range") or "")
        code, start, end = 200, 0, size - 1
        if m and size:
            if m.group(1):
                start = int(m.group(1))
                end = int(m.group(2)) if m.group(2) else size - 1
            else:
                start = max(0, size - int(m.group(2) or 0))
            end = min(end, size - 1)
            if start > end:
                return self._send(416, b"", headers={"Content-Range": f"bytes */{size}"})
            code = 206
            headers["Content-Range"] = f"bytes {start}-{end}/{size}"
        body = data[start:end + 1]
        self.send_response(code)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "sandbox; default-src 'none'")
        for k, val in headers.items():
            self.send_header(k, val)
        self.end_headers()
        if self.command != "HEAD":
            try:
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                pass

    # ---- routing ---------------------------------------------------------
    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        if not self._host_ok():
            return self._send(403, "forbidden")
        u = urlparse(self.path)
        q = {k: val[0] for k, val in parse_qs(u.query).items()}

        if u.path == "/":
            if q.get("t") and secrets.compare_digest(q["t"], self.v.token):
                return self._send(302, "", headers={
                    "Location": "/",
                    "Set-Cookie": f"wv={self.v.token}; Path=/; HttpOnly; SameSite=Strict"})
            if not self._authed():
                return self._send(403, "Open the link printed by iphone-whatsapp.")
            return self._static("index.html")
        if not self._authed():
            return self._send(403, "forbidden")
        if u.path.startswith("/static/"):
            return self._static(u.path[len("/static/"):])
        try:
            return self._api_get(u.path, q)
        except BackupError as e:
            return self._err(str(e))
        except (BrokenPipeError, ConnectionResetError):
            pass

    def do_POST(self):
        if not self._host_ok() or not self._authed():
            return self._send(403, "forbidden")
        if self.headers.get("Origin") not in (None, f"http://{self.headers.get('Host')}"):
            return self._send(403, "forbidden")
        n = int(self.headers.get("Content-Length") or 0)
        try:
            body = json.loads(self.rfile.read(min(n, 1 << 20)) or b"{}")
        except ValueError:
            return self._err("bad json")
        if self.path == "/api/unlock":
            try:
                s = self.v.unlock(body.get("backup", ""), body.get("password") or "",
                                  bool(body.get("remember")))
            except BackupError as e:
                return self._err(str(e))
            return self._json({"ok": True, "accounts": accounts_json(s)})
        return self._send(404, "not found")

    def _static(self, name):
        p = (WEB / name).resolve()
        if WEB.resolve() not in p.parents or not p.is_file():
            return self._send(404, "not found")
        ctype = mimetypes.guess_type(p.name)[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype.endswith("javascript"):
            ctype += "; charset=utf-8"
        self._send(200, p.read_bytes(), ctype, {
            "Content-Security-Policy": "default-src 'self'; img-src 'self' blob: data:; "
                                       "media-src 'self'; style-src 'self' 'unsafe-inline'; "
                                       "script-src 'self'; frame-ancestors 'none'"})

    def _session(self, q):
        s = self.v.sessions.get(q.get("b", ""))
        if not s:
            raise BackupError("locked")
        a = s.account(q.get("a", ""))
        if not a:
            raise BackupError("no-account")
        return s, a

    def _api_get(self, path, q):
        if path == "/api/state":
            return self._json({
                "canUnlock": self.v.on_unlock is not None,
                "backups": [{**b, "unlocked": b["id"] in self.v.sessions,
                             "progress": self.v.progress.get(b["id"])}
                            for b in self.v.backups],
            })
        if path == "/api/accounts":
            s = self.v.sessions.get(q.get("b", ""))
            if not s:
                raise BackupError("locked")
            return self._json(accounts_json(s))
        if path == "/api/chats":
            _, a = self._session(q)
            return self._json(a.chats())
        if path == "/api/messages":
            _, a = self._session(q)
            ints = {k: int(q[k]) for k in ("before", "after", "around") if q.get(k, "").isdigit()}
            n = min(int(q.get("n", 80)) if q.get("n", "").isdigit() else 80, 500)
            return self._json(a.messages(int(q.get("chat", 0) or 0), n=n, **ints))
        if path == "/api/search":
            _, a = self._session(q)
            text = (q.get("q") or "").strip()
            if len(text) < 2:
                return self._json([])
            chat = int(q["chat"]) if q.get("chat", "").isdigit() else None
            return self._json(a.search(text, chat))
        m = re.match(r"^/media/(\d+)$", path)
        if m:
            s, a = self._session(q)
            e = a.media_entry(int(m.group(1)), thumb=q.get("thumb") == "1")
            if e is None:
                return self._send(404, "not in backup")
            name = e.rel.rsplit("/", 1)[-1]
            return self._blob(s.read_media(e), mime_for(name), name)
        m = re.match(r"^/avatar/(.+)$", path)
        if m:
            s, a = self._session(q)
            e = a.avatar_entry(unquote(m.group(1)))
            if e is None:
                return self._send(404, "")
            return self._blob(s.read_media(e), "image/jpeg")
        return self._send(404, "not found")


__all__ = ["Viewer", "Session", "backup_info"]
