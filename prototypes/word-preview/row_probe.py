import sys, os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from pathlib import Path
sys.path.insert(0, "src")
from PySide6.QtGui import QGuiApplication, QColor
from rgpdf.models import SearchOptions
from rgpdf.search import compile_pattern, search_pdf
from rgpdf.preview import PreviewRenderWorker
pdf = next(Path(sys.argv[1]).glob("*.pdf")); app = QGuiApplication([])
opts = SearchOptions(root=pdf.parent, pattern="Agent", use_regex=False)
m = search_pdf(pdf, pdf.parent, opts, compile_pattern(opts)).matches[0]; got = {}
wk = PreviewRenderWorker(1, pdf, m.start_page, m, 2.0, False, False, 900, 1200, "#ffe128")
wk.signals.finished.connect(lambda rid, img, pc, z, pt: got.update(img=img)); wk.run()
img = got["img"]; r = m.highlights[0].rectangles[0]; y = int((r[1] + 1.2) * 2)   # a row near the top, above the glyphs
xs = range(int(r[0] * 2) - 2, int(m.highlights[0].rectangles[-1][2] * 2) + 3)
print("blue channel along row y=%d:" % y, [QColor(img.pixel(x, y)).blue() for x in xs])
