import sys, time, threading
from pathlib import Path
from rgpdf import word_conversion as wc
wc.set_converter_mode("builtin-fast")
cancel = threading.Event(); threading.Timer(float(sys.argv[2]), cancel.set).start()
t = time.perf_counter()
try:
    with wc.word_conversion_session() as converters:
        wc.convert_word_to_pdf(Path(sys.argv[1]), cache_root=Path(sys.argv[3]), converters=converters, cancel_event=cancel)
    print("NOT CANCELLED")
except wc.ConversionCancelled:
    print(f"cancelled after {time.perf_counter()-t:.1f}s")
