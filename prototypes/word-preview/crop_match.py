import sys, os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from pathlib import Path
sys.path.insert(0, "src")
from PySide6.QtGui import QGuiApplication, QImage
from PySide6.QtCore import Qt
from rgpdf.models import SearchOptions
from rgpdf.search import compile_pattern, search_pdf
from rgpdf.preview import PreviewRenderWorker
pdf = next(Path(sys.argv[1]).glob("*.pdf")); app = QGuiApplication([])
opts = SearchOptions(root=pdf.parent, pattern=sys.argv[2], use_regex=False)
res = search_pdf(pdf, pdf.parent, opts, compile_pattern(opts)); print(len(res.matches), "matches")
m = res.matches[0]; got = {}
wk = PreviewRenderWorker(1, pdf, m.start_page, m, 2.0, False, False, 900, 1200, "#ffe128")
wk.signals.finished.connect(lambda rid, img, pc, z, pt: got.update(img=img)); wk.run()
img = got["img"]; rect = m.highlights[0].rectangles[0]
x0, y0, x1, y1 = [int(v * 2.0) for v in rect]
img.copy(max(0, x0 - 150), max(0, y0 - 40), 520, 110).scaled(1040, 220, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation).save(sys.argv[3])
