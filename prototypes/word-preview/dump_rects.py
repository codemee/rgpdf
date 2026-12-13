import sys, os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from pathlib import Path
sys.path.insert(0, "src")
from PySide6.QtGui import QGuiApplication
from rgpdf.models import SearchOptions
from rgpdf.search import compile_pattern, search_pdf
pdf = next(Path(sys.argv[1]).glob("*.pdf")); app = QGuiApplication([])
opts = SearchOptions(root=pdf.parent, pattern=sys.argv[2], use_regex=False)
res = search_pdf(pdf, pdf.parent, opts, compile_pattern(opts)); m = res.matches[0]
for h in m.highlights:
    print("page", h.page_index, len(h.rectangles), "rects")
    for r in h.rectangles: print("  ", [round(v, 2) for v in r], "w=%.2f h=%.2f" % (r[2]-r[0], r[3]-r[1]))
