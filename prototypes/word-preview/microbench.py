import time, pymupdf as f
def T(label, fn):
    s = time.perf_counter(); r = fn(); print(f"{label}: {(time.perf_counter()-s)*1000:.0f} ms", flush=True); return r
font = T("Font('cjk') create", lambda: f.Font("cjk"))
print("font buffer MB:", round(len(font.buffer)/1048576, 2), "asc/desc", font.ascender, font.descender)
d = f.open(); p = d.new_page(width=595, height=842)
T("insert_font(fontbuffer) first", lambda: p.insert_font(fontname="inv", fontbuffer=font.buffer))
text = "咖啡產業趨勢摘要ADC_BITWIDTH核心原生只能測量" * 30
def many(n, page):
    for i in range(n):
        ch = text[i % len(text)]; pt = f.Point(50 + (i % 40) * 12, 100 + (i // 40) * 20)
        page.insert_text(pt, ch, fontname="inv", fontsize=10, render_mode=3, morph=(pt, f.Matrix(0.9, 1)))
T("1000 insert_text (page 1, first use of glyphs)", lambda: many(1000, p))
p2 = d.new_page(width=595, height=842); T("insert_font again on page 2", lambda: p2.insert_font(fontname="inv", fontbuffer=font.buffer))
T("1000 insert_text (page 2)", lambda: many(1000, p2))
T("1000 insert_text via TextWriter (one page)", lambda: (lambda tw: ([tw.append((50+(i%40)*12, 100+(i//40)*20), text[i % len(text)], font=font, fontsize=10) for i in range(1000)], tw.write_text(d.new_page(width=595,height=842), render_mode=3)))(f.TextWriter(f.Rect(0,0,595,842))))
T("subset_fonts", lambda: d.subset_fonts())
T("save", lambda: d.save("prototypes/word-preview/samples/mb.pdf", garbage=3, deflate=True))
import os; print("pdf KB", os.path.getsize("prototypes/word-preview/samples/mb.pdf")//1024)
