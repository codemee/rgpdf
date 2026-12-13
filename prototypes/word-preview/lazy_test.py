"""Test: can QtWebEngine be imported lazily AFTER QApplication exists (no custom scheme)?"""
import sys, threading, functools, http.server, mimetypes, time
from pathlib import Path
mimetypes.add_type("application/wasm", ".wasm"); mimetypes.add_type("text/javascript", ".mjs")
from PySide6.QtCore import Qt, QCoreApplication, QUrl, QTimer
from PySide6.QtWidgets import QApplication

ROOT = Path(__file__).parent
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(ROOT)))
threading.Thread(target=srv.serve_forever, daemon=True).start()
if "--share" in sys.argv:
    QCoreApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)
app = QApplication(sys.argv)
print("app created; WebEngine imported yet:", "PySide6.QtWebEngineWidgets" in sys.modules, flush=True)
def later():
    t = time.perf_counter()
    from PySide6.QtWebEngineWidgets import QWebEngineView   # lazy import after app exists
    from PySide6.QtWebEngineCore import QWebEnginePage
    print(f"lazy import ok {time.perf_counter()-t:.2f}s", flush=True)
    class P(QWebEnginePage):
        def javaScriptConsoleMessage(self, l, m, n, s): print("[js]", m, flush=True)
    v = QWebEngineView(); v.setPage(P(v)); v.resize(900, 700)
    v.load(QUrl(f"http://127.0.0.1:{srv.server_port}/index.html")); v.show(); app._v = v
QTimer.singleShot(500, later); QTimer.singleShot(14000, app.quit)
app.exec()
