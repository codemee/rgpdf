# Copyright (C) 2026 meebox
# SPDX-License-Identifier: AGPL-3.0-only
"""Convert .docx files to searchable PDFs without Microsoft Word or LibreOffice.

Runs in its own process (pywebview must own the main thread). A hidden system web
view loads @silurus/ooxml (MIT), renders every page to a bitmap and reports the text
runs with per-character boxes. This module lays the bitmap into a PDF page and adds an
invisible text layer whose character boxes become the highlight rectangles of rgPDF's
normal search and preview pipeline.

The process stays alive and converts one document after another, so the web view is
started once per search instead of once per file. Protocol (JSON lines):

    parent -> worker (stdin):  {"source": "...", "destination": "...", "quality": "high"|"fast"}
    worker -> parent (stdout): {"event": "ready"} | {"event": "begin", "total": N}
                               {"event": "progress", "page": n, "total": N}
                               {"event": "done"} | {"event": "error", "message": "..."}

``worker SOURCE DESTINATION`` converts a single file and exits (handy for debugging).
"""
from __future__ import annotations

import base64
import functools
import http.server
import json
import mimetypes
import os
import re
import sys
import threading
from pathlib import Path

ASSET_DIR = Path(__file__).resolve().parent / "assets" / "ooxml"
HEIGHT_EM = 1.1              # highlight block height / font size
SHIFT_EM = 0.07              # nudge the block up so it sits on the glyphs
INSET = 0.0                  # per-side gap between neighbouring character blocks (0: adjacent characters touch)
READY_TIMEOUT_SECONDS = 120
JOB_TIMEOUT_SECONDS = 900
# Bitmap resolution relative to 96 dpi, and image encoding, per quality preset.
QUALITY_PRESETS = {
    "high": {"scale": 2.0, "format": "png", "jpeg_quality": 0.9},
    "fast": {"scale": 1.25, "format": "jpeg", "jpeg_quality": 0.82},
}


def webview_available() -> bool:
    import importlib.util

    return importlib.util.find_spec("webview") is not None and (ASSET_DIR / "converter.html").is_file()


_IMPORT = re.compile(r"""(?:from|import)\s*["']\./([\w.\-]+\.m?js)["']""")


def _module_graph(entry: str = "docx.mjs") -> list[str]:
    """Files statically imported (transitively) by the renderer entry, in discovery order."""
    dist = ASSET_DIR / "dist"
    seen: list[str] = []
    pending = [entry]
    while pending:
        name = pending.pop(0)
        if name in seen or not (dist / name).is_file():
            continue
        seen.append(name)
        pending.extend(_IMPORT.findall((dist / name).read_text("utf-8", "ignore")))
    return seen


@functools.lru_cache(maxsize=1)
def _converter_page() -> str:
    """converter.html with a modulepreload hint per module.

    Without them Chromium discovers the ~70 modules level by level and fetches them one after
    another (~25 ms each from a local server); the hints let it fetch the whole graph in parallel.
    """
    page = (ASSET_DIR / "converter.html").read_text("utf-8")
    hints = "".join(f'<link rel="modulepreload" href="./dist/{name}">' for name in _module_graph())
    return page.replace("<!--modulepreload-->", hints, 1)


class _Channel:
    """Line-based JSON on the process's raw stdin/stdout (sys.std* is None under pythonw)."""

    def __init__(self) -> None:
        self._out = open(1, "wb", closefd=False)
        self._in = open(0, "rb", closefd=False)
        self._lock = threading.Lock()

    def send(self, **message) -> None:
        with self._lock:
            self._out.write(json.dumps(message, ensure_ascii=True).encode("ascii") + b"\n")
            self._out.flush()

    def lines(self):
        for raw in self._in:
            raw = raw.strip()
            if raw:
                yield json.loads(raw)


class _Handler(http.server.SimpleHTTPRequestHandler):
    current_source: dict  # shared, set by the serving loop before each job
    # Headers and body are written separately; with Nagle + delayed ACK each file cost ~25 ms on Windows.
    disable_nagle_algorithm = True
    wbufsize = 1 << 16
    protocol_version = "HTTP/1.1"   # keep-alive: no new connection per module

    def log_message(self, *_args) -> None:  # keep the worker silent
        pass

    def do_GET(self) -> None:
        if self.path.split("?")[0] in ("/", "/converter.html"):
            body = _converter_page().encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        super().do_GET()

    def translate_path(self, path: str) -> str:
        if path.split("?")[0] == "/__input.docx":
            return str(self.current_source["path"])
        return super().translate_path(path)

    def end_headers(self) -> None:
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


class _Bridge:
    """Exposed to the page as ``window.pywebview.api``; names starting with ``_`` stay private."""

    def __init__(self, channel: _Channel | None) -> None:
        import pymupdf

        self._pymupdf = pymupdf
        self._channel = channel
        self._font = pymupdf.Font("cjk")
        self._pdf = None
        self._destination: Path | None = None
        self._total = 0
        self.error: str | None = None
        self.ready_event = threading.Event()
        self.finished = threading.Event()

    # --- job lifecycle (called from the serving thread) ---
    def start_job(self, destination: Path) -> None:
        self._pdf = self._pymupdf.open()
        self._destination = destination
        self._total = 0
        self.error = None
        self.finished.clear()

    # --- called from the page ---
    def ready(self) -> None:
        self.ready_event.set()


    def begin(self, page_count: int) -> None:
        self._total = int(page_count)
        if self._channel:
            self._channel.send(event="begin", total=self._total)

    def page(self, index, width_pt, height_pt, css_width, image_base64, runs_json, encoding="image", pixel_width=0, pixel_height=0) -> None:
        runs = json.loads(runs_json)
        page = self._pdf.new_page(width=width_pt, height=height_pt)
        self._place_image(page, base64.b64decode(image_base64), encoding, pixel_width, pixel_height)
        stream = self._text_layer(runs, width_pt / css_width, height_pt)
        if stream:
            page.insert_font(fontname="inv", fontbuffer=self._font.buffer)   # PyMuPDF embeds it once per document
            xref = self._pdf.get_new_xref()
            self._pdf.update_object(xref, "<<>>")
            self._pdf.update_stream(xref, stream)
            contents = page.get_contents() + [xref]
            self._pdf.xref_set_key(page.xref, "Contents", "[" + " ".join(f"{c} 0 R" for c in contents) + "]")
        if self._channel:
            self._channel.send(event="progress", page=int(index) + 1, total=self._total)

    def _place_image(self, page, data: bytes, encoding: str, width: int, height: int) -> None:
        """Put the page bitmap on the page.

        ``rgb-deflate`` is an RGB pixel stream the web view already deflated; it is embedded untouched.
        Going through insert_image() instead decodes a PNG to raw pixels (~10 MB a page, ~760 MB for 73
        pages) and deflates them all at save time, which showed as a ~9 s stall after the last page.
        JPEG data is passed through by insert_image() as it is.
        """
        if encoding != "rgb-deflate":
            page.insert_image(page.rect, stream=data)
            return
        xref = self._pdf.get_new_xref()
        self._pdf.update_object(
            xref,
            f"<</Type/XObject/Subtype/Image/Width {width}/Height {height}/ColorSpace/DeviceRGB"
            f"/BitsPerComponent 8/Filter/FlateDecode>>",
        )
        self._pdf.update_stream(xref, data, new=True, compress=False)
        self._pdf.xref_set_key(xref, "Filter", "/FlateDecode")   # update_stream() drops the key
        page.insert_image(page.rect, xref=xref)
    def _text_layer(self, runs, scale: float, page_height: float) -> bytes:
        """Invisible text (render mode 3), one glyph per character, in reading order.

        Written as a raw content stream: page.insert_text()/TextWriter cost ~3 ms per character,
        this costs microseconds. Each character's box (what search results highlight) is set through
        the text matrix: height ~ HEIGHT_EM x font size centred on Word's own highlight bounds, and
        a horizontal scale that makes the glyph advance equal the character's width.
        """
        font = self._font
        ascender, descender = font.ascender, font.descender
        glyphs: dict[str, tuple[int, float]] = {}
        operations = ["q BT 3 Tr"]
        for run in runs:
            size = run["fs"] * scale
            bounds = run["hb"] or {"y": run["y"], "height": run["h"]}
            centre = (bounds["y"] + bounds["height"] / 2 - SHIFT_EM * run["fs"]) * scale
            top = centre - HEIGHT_EM * size / 2
            effective = HEIGHT_EM * size / (ascender - descender)   # char bbox height = (asc - desc) * size
            baseline = page_height - (top + ascender * effective)   # PDF y axis points up
            for start, end, cluster_x, cluster_width in run["c"]:
                text = run["t"][start:end]
                if len(text) != 1 or text.isspace():
                    continue
                if text not in glyphs:
                    glyphs[text] = (font.has_glyph(ord(text)), font.glyph_advance(ord(text)))
                glyph, advance = glyphs[text]
                width = cluster_width * scale * (1 - 2 * INSET)
                if not glyph or advance <= 0 or width <= 0:
                    continue
                x = (run["x"] + cluster_x) * scale + cluster_width * scale * INSET
                squeeze = width / (advance * effective)
                operations.append(
                    f"/inv {effective:.3f} Tf {squeeze:.4f} 0 0 1 {x:.2f} {baseline:.2f} Tm <{glyph:04x}> Tj"
                )
        operations.append("ET Q")
        return "\n".join(operations).encode("ascii") if len(operations) > 2 else b""
    def done(self, error: str) -> None:
        if error:
            self.error = error
        else:
            try:
                self._pdf.subset_fonts()
                # Not deflate=True: it would deflate the already-deflated page bitmaps a second time.
                self._pdf.save(self._destination, garbage=3, deflate_fonts=True)
            except Exception as exc:  # report through the job result
                self.error = f"{type(exc).__name__}: {exc}"
        self._pdf = None
        self.finished.set()


def _serve(jobs, channel: _Channel | None) -> int:
    # A hidden window is throttled by Chromium (parsing a 24 MB document took 17 s instead of 7 s).
    # These WebView2 switches keep the page running at full speed; other engines ignore the variable.
    unthrottle = ("--disable-background-timer-throttling --disable-renderer-backgrounding "
                  "--disable-backgrounding-occluded-windows --disable-features=CalculateNativeWinOcclusion")
    existing = os.environ.get("WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS", "")
    if unthrottle not in existing:
        os.environ["WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS"] = f"{existing} {unthrottle}".strip()

    import webview

    mimetypes.add_type("application/wasm", ".wasm")
    mimetypes.add_type("text/javascript", ".mjs")
    source: dict = {"path": None}
    handler = type("Handler", (_Handler,), {"current_source": source})
    server = http.server.ThreadingHTTPServer(
        ("127.0.0.1", 0), functools.partial(handler, directory=str(ASSET_DIR))
    )
    threading.Thread(target=server.serve_forever, daemon=True).start()
    bridge = _Bridge(channel)
    window = webview.create_window(
        "rgPDF", f"http://127.0.0.1:{server.server_port}/converter.html", hidden=True, js_api=bridge,
    )
    status = {"code": 0}

    def report(**message) -> None:
        if channel:
            channel.send(**message)
        elif message.get("event") == "error":
            print(message["message"], file=sys.stderr)

    def run_jobs() -> None:
        try:
            if not bridge.ready_event.wait(READY_TIMEOUT_SECONDS):
                report(event="error", message="The web view did not start in time.")
                status["code"] = 1
                return
            report(event="ready")
            for job in jobs:
                source["path"] = Path(job["source"]).resolve()
                bridge.start_job(Path(job["destination"]).resolve())
                options = QUALITY_PRESETS.get(job.get("quality", "high"), QUALITY_PRESETS["high"])
                window.evaluate_js(f"window.__convert({json.dumps(options)}); 0")
                if not bridge.finished.wait(JOB_TIMEOUT_SECONDS):
                    report(event="error", message="The web view did not finish rendering in time.")
                    status["code"] = 1
                    return
                if bridge.error:
                    report(event="error", message=bridge.error)
                    status["code"] = 1
                    if channel is None:
                        return
                else:
                    report(event="done")
        finally:
            window.destroy()

    try:
        webview.start(run_jobs)
    finally:
        server.shutdown()
    return status["code"]


def main(argv: list[str] | None = None) -> int:
    arguments = sys.argv[1:] if argv is None else argv
    try:
        if len(arguments) == 2:  # one-shot: SOURCE DESTINATION
            return _serve(iter([{"source": arguments[0], "destination": arguments[1]}]), None)
        channel = _Channel()
        return _serve(channel.lines(), channel)
    except Exception as exc:
        print(f"{type(exc).__name__}: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
