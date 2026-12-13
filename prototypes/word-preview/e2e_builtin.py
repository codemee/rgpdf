import sys, time
from pathlib import Path
from rgpdf import word_conversion as wc
wc.set_converter_mode("builtin")
print("converters:", [n for n,_ in wc.available_converters()])
src = Path(sys.argv[1]); t = time.perf_counter()
out = wc.convert_word_to_pdf(src, cache_root=Path(sys.argv[2]))
print("pdf:", out, f"{out.stat().st_size/1024:.0f} KB", f"{time.perf_counter()-t:.1f}s")
t = time.perf_counter()
print("cache hit:", wc.convert_word_to_pdf(src, cache_root=Path(sys.argv[2])) == out, f"{time.perf_counter()-t:.2f}s")
