"""Run rgPDF's own search + preview renderer on a converted PDF. usage: python rgpdf_check.py x.pdf outdir"""
import sys, os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from PySide6.QtGui import QGuiApplication
from rgpdf.models import SearchOptions
from rgpdf.search import compile_pattern, search_pdf
from rgpdf.preview import PreviewRenderWorker

pdf = Path(sys.argv[1]).resolve(); out = Path(sys.argv[2]); out.mkdir(exist_ok=True)
app = QGuiApplication([])
cases = [("ADC_BITWIDTH", False, False), (r"0 ~ \d+", True, False), ("ESP32-S3", False, False),
         ("下表列舉衰減器", False, False), ("下表列舉衰減器", False, True), ("ADC_ATTEN_DB_12", False, False)]
for i, (pat, rx, wrap) in enumerate(cases):
    opts = SearchOptions(root=pdf.parent, pattern=pat, use_regex=rx, ignore_line_wraps=wrap)
    res = search_pdf(pdf, pdf.parent, opts, compile_pattern(opts))
    print(f"{pat!r} regex={rx} ignore_wraps={wrap}: {len(res.matches)} matches")
    for m in res.matches[:3]: print("   ", m.start_page, repr(m.matched_text), "|", m.context[:60])
    if res.matches:
        m = res.matches[0]; got = {}
        wk = PreviewRenderWorker(1, pdf, m.start_page, m, 1.6, False, False, 900, 1200, "#ffe128")
        wk.signals.finished.connect(lambda rid, img, pc, z, pt: got.update(img=img))
        wk.run()
        if "img" in got: got["img"].save(str(out / f"case{i}.png"))
