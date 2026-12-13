"""Prototype: load @silurus/ooxml in QtWebEngine via a custom app:// scheme."""
import sys, mimetypes
from pathlib import Path
from PySide6.QtCore import QUrl, QByteArray, QBuffer, QIODevice
from PySide6.QtWidgets import QApplication
from PySide6.QtWebEngineCore import (QWebEngineUrlScheme, QWebEngineUrlSchemeHandler,
    QWebEngineUrlRequestJob, QWebEnginePage)
from PySide6.QtWebEngineWidgets import QWebEngineView

ROOT = Path(getattr(sys, "_MEIPASS", Path(__file__).parent)).resolve()
mimetypes.add_type("application/wasm", ".wasm")
mimetypes.add_type("text/javascript", ".mjs")

class Handler(QWebEngineUrlSchemeHandler):
    def requestStarted(self, job: QWebEngineUrlRequestJob):
        rel = job.requestUrl().path().lstrip("/")
        p = (ROOT / rel).resolve()
        if ROOT not in p.parents and p != ROOT or not p.is_file():
            job.fail(QWebEngineUrlRequestJob.Error.UrlNotFound); return
        buf = QBuffer(job); buf.setData(QByteArray(p.read_bytes())); buf.open(QIODevice.OpenModeFlag.ReadOnly)
        mime = mimetypes.guess_type(p.name)[0] or "application/octet-stream"
        job.reply(QByteArray(mime.encode()), buf)

class Page(QWebEnginePage):
    def javaScriptConsoleMessage(self, level, msg, line, src):
        print(f"[js] {msg}", flush=True)
        import os
        if os.environ.get("WV_LOG"):
            with open(os.environ["WV_LOG"], "a", encoding="utf-8") as fh: fh.write(msg + "\n")

def main():
    scheme = QWebEngineUrlScheme(b"app")
    scheme.setSyntax(QWebEngineUrlScheme.Syntax.Path)
    scheme.setFlags(QWebEngineUrlScheme.Flag.SecureScheme | QWebEngineUrlScheme.Flag.LocalAccessAllowed
                    | QWebEngineUrlScheme.Flag.CorsEnabled | QWebEngineUrlScheme.Flag.FetchApiAllowed)
    QWebEngineUrlScheme.registerScheme(scheme)
    app = QApplication(sys.argv)
    view = QWebEngineView(); page = Page(view); view.setPage(page)
    h = Handler(); page.profile().installUrlSchemeHandler(b"app", h)
    view.resize(1100, 800); view.load(QUrl("app://local/index.html")); view.show()
    sys.exit(app.exec())
main()



