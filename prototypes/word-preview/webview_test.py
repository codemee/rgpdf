"""Test: pywebview (system WebView2) hidden window renders ooxml canvases? Needs: uv run --with pywebview"""
import sys, threading, functools, http.server, mimetypes, time
from pathlib import Path
import webview
mimetypes.add_type("application/wasm", ".wasm"); mimetypes.add_type("text/javascript", ".mjs")
ROOT = Path(__file__).parent
class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Q, directory=str(ROOT)))
threading.Thread(target=srv.serve_forever, daemon=True).start()
hidden = "--visible" not in sys.argv
w = webview.create_window("t", f"http://127.0.0.1:{srv.server_port}/index.html", hidden=hidden, width=1000, height=800)
def work():
    time.sleep(8)
    print("log:", w.evaluate_js("document.getElementById('log').textContent"), flush=True)
    print("canvases:", w.evaluate_js("document.querySelectorAll('canvas').length"))
    print("png len:", w.evaluate_js("(()=>{const c=document.querySelector('canvas');return c?c.width+'x'+c.height+' '+c.toDataURL('image/png').length:'none'})()"))
    print("UA:", w.evaluate_js("navigator.userAgent"))
    w.destroy()
webview.start(work)
