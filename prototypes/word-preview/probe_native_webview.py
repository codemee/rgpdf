# Copyright (C) 2026 meebox
# SPDX-License-Identifier: AGPL-3.0-only
"""Verify progressive DOCX search and rendering in the system web view."""

import argparse
import base64
import functools
import http.server
import json
import mimetypes
import os
import sys
from pathlib import Path
from queue import Empty, Queue
from threading import Thread
from time import perf_counter

import webview

from direct_docx_index import extract_pages
from rgpdf.models import SearchOptions
from rgpdf.ooxml_worker import ASSET_DIR, _Handler, _module_graph
from rgpdf.search import compile_pattern, find_matches


PAGE = Path(__file__).with_name("direct_preview.html")
BRIDGE = b"""
const qt = {webChannelTransport: null};
function QWebChannel(_transport, connect) {
  const ready = () => connect({objects: {preview: window.pywebview.api}});
  if (window.pywebview?.api) ready();
  else window.addEventListener('pywebviewready', ready, {once: true});
}
"""


class Handler(_Handler):
    def do_GET(self):
        route = self.path.split("?", 1)[0]
        if route == "/qwebchannel.js":
            data, mime = BRIDGE, "text/javascript"
        elif route == "/direct_preview.html":
            hints = "".join(f'<link rel="modulepreload" href="/dist/{name}">' for name in _module_graph())
            data = PAGE.read_text(encoding="utf-8").replace("<script src=", hints + "<script src=", 1).encode()
            mime = "text/html; charset=utf-8"
        else:
            return super().do_GET()
        self.send_response(200)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def translate_path(self, path):
        if path.split("?", 1)[0] == "/input.docx":
            path = "/__input.docx"
        return super().translate_path(path)


class Bridge:
    def __init__(self):
        self._events = Queue()

    def ready(self):
        self._events.put(("ready",))

    def partial(self, revision, pages):
        self._events.put(("partial", revision, pages))

    def partialRendered(self, revision, request, image):
        self._events.put(("image", revision, request, image))

    def indexed(self, pages, layout_ms, runs_ms):
        self._events.put(("complete", pages, layout_ms, runs_ms))

    def failed(self, message):
        self._events.put(("error", message))


def verify(window, bridge, options):
    if bridge._events.get(timeout=30) != ("ready",):
        raise RuntimeError("The web view did not initialize.")
    compiled = compile_pattern(options)
    started = perf_counter()
    deadline = started + 120
    window.run_js("window.openDocx()")
    requests = {}
    first_image = None
    while True:
        kind, *data = bridge._events.get(timeout=max(0, deadline - perf_counter()))
        elapsed = perf_counter() - started
        if kind == "error":
            raise RuntimeError(data[0])
        if kind == "partial" and first_image is None:
            revision, pages = data
            document = extract_pages(json.loads(pages))
            matches = find_matches(document, compiled, options.regex_timeout_seconds)
            if matches:
                match = matches[0]
                request = len(requests)
                requests[request] = (revision, match)
                window.run_js(f"window.renderDocxPage({match.start_page}, 1, {revision}, {request})")
        elif kind == "image" and first_image is None:
            revision, request, image = data
            expected_revision, match = requests[request]
            png = base64.b64decode(image, validate=True)
            if revision != expected_revision or not match.highlights or not png.startswith(b"\x89PNG\r\n\x1a\n"):
                raise RuntimeError("The early preview did not include both a page image and match coordinates.")
            first_image = elapsed
            print(f"Early page {match.start_page + 1} with highlight coordinates: {elapsed:.2f} s "
                  f"({len(png):,} PNG bytes)")
        elif kind == "complete":
            pages, layout_ms, runs_ms = data
            document = extract_pages(json.loads(pages))
            matches = find_matches(document, compiled, options.regex_timeout_seconds)
            if not matches:
                raise RuntimeError("The completed layout did not contain the requested search term.")
            print(f"Complete: {elapsed:.2f} s, {document.page_count} pages, {len(matches)} matches "
                  f"(layout {layout_ms:.0f} ms, page runs {runs_ms:.0f} ms)")
            if first_image is None:
                raise RuntimeError("No matching page image arrived before the completed results.")
            return


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("docx", type=Path)
    parser.add_argument("pattern")
    args = parser.parse_args()
    source = args.docx.resolve()
    if not source.is_file() or source.suffix.lower() != ".docx":
        parser.error("Provide an existing DOCX with a search term on an early page.")
    guis = {"win32": "edgechromium", "darwin": "cocoa"}
    if sys.platform not in guis:
        parser.error("This probe supports the system web views on Windows and macOS.")
    if sys.platform == "win32":
        switches = ("--disable-background-timer-throttling --disable-renderer-backgrounding "
                    "--disable-backgrounding-occluded-windows --disable-features=CalculateNativeWinOcclusion")
        existing = os.environ.get("WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS", "")
        os.environ["WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS"] = f"{existing} {switches}".strip()
    mimetypes.add_type("application/wasm", ".wasm")
    mimetypes.add_type("text/javascript", ".mjs")
    handler = type("ProbeHandler", (Handler,), {"current_source": {"path": source}})
    with http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(handler, directory=str(ASSET_DIR))) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        bridge = Bridge()
        window = webview.create_window(
            "rgPDF WebView probe", f"http://127.0.0.1:{server.server_port}/direct_preview.html",
            hidden=True, js_api=bridge,
        )
        result = 1

        def run():
            nonlocal result
            try:
                renderer = webview.guilib.renderer
                expected = {"win32": "edgechromium", "darwin": "wkwebview"}[sys.platform]
                if renderer != expected or any(name.startswith("PySide6.QtWebEngine") for name in sys.modules):
                    raise RuntimeError(f"Expected the native web view without Qt WebEngine, got {renderer}.")
                print(f"Renderer: {renderer}", flush=True)
                verify(window, bridge, SearchOptions(source.parent, args.pattern))
                result = 0
            except Empty:
                print("Timed out waiting for the system web view.", file=sys.stderr)
            except Exception as error:
                print(str(error), file=sys.stderr)
            finally:
                window.destroy()

        try:
            webview.start(run, gui=guis[sys.platform], private_mode=True)
        finally:
            server.shutdown()
    return result


if __name__ == "__main__":
    sys.exit(main())
