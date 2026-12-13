"""Profile the converter: per-stage timing on both sides. usage: python profile_convert.py doc.docx out.pdf [maxPages] [visible]"""
import sys, time, json, base64
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from rgpdf import ooxml_worker as ow
ow.ASSET_DIR = Path(__file__).parent / "profile_assets"
ow.QUALITY_PRESETS["high"]["maxPages"] = int(sys.argv[3]) if len(sys.argv) > 3 else 0
T0 = time.perf_counter()

class B(ow._Bridge):
    def ready(self): print(f"[py] web view ready after {time.perf_counter()-T0:.1f}s since process start", flush=True); super().ready()
    def profile(self, js): self.js = json.loads(js)
    def page(self, index, width_pt, height_pt, css_width, png_base64, runs_json):
        t = time.perf_counter(); super().page(index, width_pt, height_pt, css_width, png_base64, runs_json)
        d = (time.perf_counter() - t) * 1000; self.stats = getattr(self, "stats", []); self.stats.append(d)
        return round(d)
    def done(self, error):
        t = time.perf_counter(); super().done(error); self.save_ms = (time.perf_counter() - t) * 1000
        js = getattr(self, "js", {}); pages = js.pop("pages", [])
        print("[js stages ms]", js, flush=True)
        if pages:
            avg = lambda k: sum(p[k] for p in pages) / len(pages)
            print(f"[js per page avg ms] render={avg('render'):.0f} collect={avg('collect'):.0f} encode={avg('encode'):.0f} json={avg('json'):.0f} roundtrip={avg('roundtrip'):.0f}  payload={avg('kb'):.0f} KB")
            py = [p['py'] for p in pages]; print(f"[py handler avg ms] {sum(py)/len(py):.0f} (incl. my profiling overhead; first={py[0]})")
            st = self.stats; rest = st[1:] or st; print(f'[py handler ms] first={st[0]:.0f} others avg={sum(rest)/len(rest):.0f}')
            rt = avg('roundtrip'); print(f'[=> transport overhead per page] roundtrip {rt:.0f} - py handler {sum(rest)/len(rest):.0f} = {rt-sum(rest)/len(rest):.0f} ms')
        print(f"[py] save: {self.save_ms/1000:.1f}s")

ow._Bridge = B
if len(sys.argv) > 4:
    import webview
    _orig = webview.create_window
    webview.create_window = lambda *a, **k: _orig(*a, **{**k, "hidden": False})
print("[py] start", flush=True)
code = ow._serve(iter([{"source": sys.argv[1], "destination": sys.argv[2]}]), None)
print(f"[py] total {time.perf_counter()-T0:.1f}s exit={code}")

