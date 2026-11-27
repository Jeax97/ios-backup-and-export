#!/usr/bin/env python3
"""
Load the WhatsApp viewer page in an offscreen Qt WebEngine (the same engine as
the iphone-gui tab) and report JavaScript errors as JSON.

    whatsapp-pagecheck.py URL_WITH_TOKEN LANG FRAGMENT [FRAGMENT...]

Each FRAGMENT is a URL hash such as "a=main&c=3"; when it names a chat, the
check also asserts that the conversation actually rendered.
"""

import json
import os
import sys
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--disable-gpu")

from PySide6.QtCore import QEventLoop, QLocale, QUrl  # noqa: E402
from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

url, lang, frags = sys.argv[1], sys.argv[2], sys.argv[3:]
QLocale.setDefault(QLocale(lang))
app = QApplication([])
errors = []


class Page(QWebEnginePage):
    def javaScriptConsoleMessage(self, level, msg, line, source):
        if level == QWebEnginePage.JavaScriptConsoleMessageLevel.ErrorMessageLevel:
            errors.append(f"{msg} ({source.rsplit('/', 1)[-1]}:{line})")


profile = QWebEngineProfile()          # off the record
profile.setHttpAcceptLanguage(lang)
page = Page(profile)


def spin(secs, until=None):
    end = time.time() + secs
    while time.time() < end and not (until and until()):
        app.processEvents(QEventLoop.AllEvents, 50)
        time.sleep(0.01)


def js(code):
    box = {}
    page.runJavaScript(code, 0, lambda r: box.setdefault("r", r))
    spin(5, lambda: "r" in box)
    return box.get("r")


done = {}
page.loadFinished.connect(lambda ok: done.setdefault("ok", ok))
page.load(QUrl(url))                   # sets the auth cookie, lands on "/"
spin(15, lambda: "ok" in done)
results = {"lang": js("LANG"), "errors": errors, "missing": []}
for f in frags:
    page.runJavaScript(f"location.hash = {json.dumps(f)}; location.reload();")
    spin(1)
    chat = dict(p.split("=", 1) for p in f.split("&")).get("c")
    if chat:
        ok = lambda: js(f"!!document.querySelector('.msg, .sys') && "  # noqa: E731
                        f"(typeof S !== 'undefined' && S.chat && S.chat.id == {chat})")
        spin(10, ok)
        if not ok():
            results["missing"].append(f)
    else:
        spin(2)
print(json.dumps(results))
