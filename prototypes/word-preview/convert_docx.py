"""Prototype: docx -> searchable PDF via @silurus/ooxml in a hidden pywebview window.
usage: uv run --with pywebview --with pymupdf python convert_docx.py in.docx out.pdf
"""
import sys, json, base64, threading, functools, http.server, mimetypes, time
from pathlib import Path
import webview, pymupdf as fitz

mimetypes.add_type("application/wasm", ".wasm"); mimetypes.add_type("text/javascript", ".mjs")
ROOT = Path(__file__).parent
HEIGHT_EM, SHIFT_EM, INSET = 1.1, 0.07, 0.03   # highlight block: height/font size, upward nudge, per-side gap
src, dst = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()

class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self, fmt, *a):
        import os
        if os.environ.get("WV_TRACE"): open(os.environ["WV_TRACE"], "a").write(a[0] + "\n")
    def translate_path(self, path):
        if path.split("?")[0] == "/__input.docx": return str(src)
        return super().translate_path(path)

class Api:
    def __init__(self):
        self._pdf = fitz.open(); self._font = fitz.Font("cjk"); self._err = None
        self._t0 = time.perf_counter(); self.dumped = []
    def begin(self, n): print(f"pages={n}", flush=True)
    def page(self, i, wpt, hpt, css_w, cw, ch, b64, runs_json, st=''):
        t_in=time.perf_counter()
        png = base64.b64decode(b64); runs = json.loads(runs_json)
        if i == 0: print(f"canvas {cw}x{ch}, cssW={css_w:.1f}, first runs:", runs[:3], flush=True)
        page = self._pdf.new_page(width=wpt, height=hpt)
        page.insert_image(page.rect, stream=png)
        k = wpt / css_w                       # css px -> pt
        page.insert_font(fontname="inv", fontbuffer=self._font.buffer)
        asc, desc = self._font.ascender, self._font.descender     # em units, desc < 0
        for r in runs:
            fs = r["fs"] * k
            hb = r["hb"] or {"y": r["y"], "height": r["h"]}
            # Target highlight block (rgPDF draws each character's bbox): height ~ HEIGHT_EM x font size,
            # centred in Word's own highlight bounds, nudged up so it sits on the glyphs.
            centre = (hb["y"] + hb["height"] / 2 - SHIFT_EM * r["fs"]) * k
            top = centre - HEIGHT_EM * fs / 2
            fs_eff = HEIGHT_EM * fs / (asc - desc)           # bbox height = (asc - desc) * fs_eff
            origin_y = top + asc * fs_eff
            for s, e, cx, cwid in r["c"]:
                ch_ = r["t"][s:e]
                if not ch_.strip(): continue
                w = cwid * k * (1 - 2 * INSET)
                x = (r["x"] + cx) * k + cwid * k * INSET
                adv = self._font.text_length(ch_, fontsize=fs_eff)
                if adv <= 0: continue
                sx = w / adv                                  # horizontal squeeze so bbox width = w
                p = fitz.Point(x, origin_y)
                page.insert_text(p, ch_, fontname="inv", fontsize=fs_eff, render_mode=3,
                                 morph=(p, fitz.Matrix(sx, 1)))
        print(f"page {i} js[render/collect/encode]={st} py={time.perf_counter()-t_in:.2f}s t={time.perf_counter()-self._t0:.1f}s", flush=True)
    def done(self, err):
        self._err = err or None
        if err: print("JS ERROR", err, flush=True)
        else:
            self._pdf.subset_fonts(); self._pdf.save(dst, garbage=3, deflate=True)
            print(f"saved {dst} {dst.stat().st_size/1024:.0f} KB in {time.perf_counter()-self._t0:.1f}s", flush=True)
        threading.Timer(0.2, lambda: webview.windows[0].destroy()).start()

srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(H, directory=str(ROOT)))
threading.Thread(target=srv.serve_forever, daemon=True).start()
webview.create_window("conv", f"http://127.0.0.1:{srv.server_port}/converter.html?"+__import__("os").environ.get("WV_QS",""), hidden=True, js_api=Api())
webview.start()


