"""Prototype: docx -> searchable PDF via @silurus/ooxml in a hidden pywebview window.
usage: uv run --with pywebview --with pymupdf python convert_docx.py in.docx out.pdf
"""
import sys, json, base64, threading, functools, http.server, mimetypes, time
from pathlib import Path
import webview, pymupdf as fitz

mimetypes.add_type("application/wasm", ".wasm"); mimetypes.add_type("text/javascript", ".mjs")
ROOT = Path(__file__).parent
src, dst = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()

class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
    def translate_path(self, path):
        if path.split("?")[0] == "/__input.docx": return str(src)
        return super().translate_path(path)

class Api:
    def __init__(self):
        self._pdf = fitz.open(); self._font = fitz.Font("cjk"); self._err = None
        self._t0 = time.perf_counter(); self.dumped = []
    def begin(self, n): print(f"pages={n}", flush=True)
    def page(self, i, wpt, hpt, css_w, cw, ch, b64, runs_json):
        png = base64.b64decode(b64); runs = json.loads(runs_json)
        if i == 0: print(f"canvas {cw}x{ch}, cssW={css_w:.1f}, first runs:", runs[:3], flush=True)
        page = self._pdf.new_page(width=wpt, height=hpt)
        page.insert_image(page.rect, stream=png)
        k = wpt / css_w                       # css px -> pt
        tw = fitz.TextWriter(page.rect)
        for r in runs:
            fs = r["fs"] * k
            for s, e, cx, cwid in r["c"]:
                ch_ = r["t"][s:e]
                if not ch_.strip(): continue
                x = (r["x"] + cx) * k
                base = (r["y"] + r["fs"]) * k    # GUESS: y is top of line box; refined after visual check
                tw.append((x, base), ch_, font=self._font, fontsize=fs)
        tw.write_text(page, render_mode=3)
        print(f"page {i} ok runs={len(runs)} t={time.perf_counter()-self._t0:.1f}s", flush=True)
    def done(self, err):
        self._err = err or None
        if err: print("JS ERROR", err, flush=True)
        else:
            self._pdf.subset_fonts(); self._pdf.save(dst, garbage=3, deflate=True)
            print(f"saved {dst} {dst.stat().st_size/1024:.0f} KB in {time.perf_counter()-self._t0:.1f}s", flush=True)
        threading.Timer(0.2, lambda: webview.windows[0].destroy()).start()

srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(H, directory=str(ROOT)))
threading.Thread(target=srv.serve_forever, daemon=True).start()
webview.create_window("conv", f"http://127.0.0.1:{srv.server_port}/converter.html", hidden=True, js_api=Api())
webview.start()
