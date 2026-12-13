import sys, pymupdf as fitz
doc = fitz.open(sys.argv[1]); pg = doc[0]
raw = pg.get_text("rawdict", sort=True)
chars = [c for b in raw["blocks"] if b["type"]==0 for l in b["lines"] for s in l["spans"] for c in s["chars"]]
print("pages", len(doc), "chars p0", len(chars), "text:", pg.get_text()[:60].replace("\n","|"))
for c in chars[:3]: print(c["c"], [round(v,1) for v in c["bbox"]])
print("expected title hb (pt): x 72, y 72..102, charW 26 ; fontsize 26")
print("search 咖啡 total:", sum(len(p.search_for("咖啡")) for p in doc))
# visual: draw search hits for 咖啡 over the page
for p in doc:
    for r in p.search_for("咖啡"): p.draw_rect(r, color=None, fill=(1,0.86,0), fill_opacity=0.35)
doc[0].get_pixmap(matrix=fitz.Matrix(1.3,1.3)).save(sys.argv[2])
