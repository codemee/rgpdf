import time, pymupdf as f
font = f.Font("cjk"); text = "咖啡產業趨勢摘要ADC_BITWIDTH核心原生只能測量" * 30
def T(label, fn):
    s = time.perf_counter(); r = fn(); print(f"{label}: {(time.perf_counter()-s)*1000:.0f} ms", flush=True); return r
d = f.open()
def per_char_writer(page, n):
    for i in range(n):
        ch = text[i % len(text)]; sx = 0.8 + (i % 7) * 0.05
        tw = f.TextWriter(page.rect); tw.append(f.Point((50 + (i % 40) * 12) / sx, 100 + (i // 40) * 20), ch, font=font, fontsize=10)
        tw.write_text(page, morph=(f.Point(0, 0), f.Matrix(sx, 1)), render_mode=3)
p = d.new_page(width=595, height=842); T("1000 x (TextWriter+write_text w/ morph) page1", lambda: per_char_writer(p, 1000))
p = d.new_page(width=595, height=842); T("1000 x (TextWriter+write_text w/ morph) page2", lambda: per_char_writer(p, 1000))
# raw content stream
def raw_stream(page, n):
    gid = {}
    ops = ["BT 3 Tr"]
    for i in range(n):
        ch = text[i % len(text)]
        g = gid.get(ch) or gid.setdefault(ch, font.has_glyph(ord(ch)))
        sx = 0.8 + (i % 7) * 0.05
        ops.append(f"/inv 10 Tf {sx:.3f} 0 0 1 {50 + (i % 40) * 12:.2f} {100 + (i // 40) * 20:.2f} Tm <{g:04x}> Tj")
    ops.append("ET")
    return "\n".join(ops).encode()
p = d.new_page(width=595, height=842); p.insert_font(fontname="inv", fontbuffer=font.buffer)
data = T("build raw ops (1000 chars)", lambda: raw_stream(p, 1000))
def attach(page, data):
    x = d.get_new_xref(); d.update_object(x, "<<>>"); d.update_stream(x, data)
    cur = page.get_contents()
    d.xref_set_key(page.xref, "Contents", "[" + " ".join(f"{c} 0 R" for c in cur + [x]) + "]")
T("attach stream", lambda: attach(p, data))
print("extracted:", repr(p.get_text()[:40]), "| chars:", sum(len(l['spans'][0]['chars']) for b in p.get_text('rawdict')['blocks'] if b['type']==0 for l in b['lines']))
