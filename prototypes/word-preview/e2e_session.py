import sys, time
from pathlib import Path
out = open(sys.argv[3], "w", encoding="utf-8", buffering=1)
from rgpdf import word_conversion as wc
wc.set_converter_mode(sys.argv[4])
cache = Path(sys.argv[2])
with wc.word_conversion_session() as converters:
    print("converters:", [n for n,_ in converters], file=out)
    for name in sys.argv[1].split(";"):
        src = Path(name); t = time.perf_counter(); last = []
        pdf = wc.convert_word_to_pdf(src, cache_root=cache, converters=converters,
                                      progress=lambda d, t_: last.append((d, t_)))
        print(f"{src.name}: {time.perf_counter()-t:.1f}s {pdf.stat().st_size/1024:.0f} KB progress={last[:2]}..{last[-1:]}", file=out)
print("done", file=out)
