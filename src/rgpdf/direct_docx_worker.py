# Copyright (C) 2026 meebox
# SPDX-License-Identifier: AGPL-3.0-only
"""Run DOCX layout and page rendering in a hidden system WebView."""

import functools
import http.server
import json
import mimetypes
import os
import sys
import time
from pathlib import Path
from queue import Empty, Queue
from threading import Thread

MARKS = {"python_started": time.time()}

import webview

MARKS["webview_imported"] = time.time()

from rgpdf.ooxml_worker import ASSET_DIR, _Handler, _module_graph

MARKS["modules_imported"] = time.time()


PAGE = ASSET_DIR / "direct_preview.html"


class Handler(_Handler):
    def do_GET(self):
        route = self.path.split("?", 1)[0]
        if route == "/direct_preview.html":
            hints = "".join(f'<link rel="modulepreload" href="/dist/{name}">' for name in _module_graph())
            if os.environ.get("RGPDF_DOCX_TRACE"):
                hints += "<script>window.rgpdfTrace = true</script>"
            data = PAGE.read_text(encoding="utf-8").replace("<!--modulepreload-->", hints).encode()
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
        MARKS["page_ready"] = time.time()
        self._events.put(("ready",))

    def partial(self, revision, pages, first=0):
        self._events.put(("partial", revision, pages, first))

    def partialRendered(self, revision, request, image):
        self._events.put(("image", revision, request, image))

    def indexed(self, pages, layout_ms, runs_ms, sizes):
        self._events.put(("complete", pages, layout_ms, runs_ms, sizes))

    def rendered(self, page, image, elapsed_ms, runs):
        self._events.put(("rendered", page, image, elapsed_ms, runs))

    def trace(self, label, value):
        self._events.put(("trace", label, value))

    def failed(self, message):
        self._events.put(("error", message))


def run_interactive(window, bridge, source):
    if bridge._events.get(timeout=30) != ("ready",):
        raise RuntimeError("The web view did not initialize.")

    output = open(1, "wb", closefd=False)

    def send(event):
        output.write(json.dumps(event).encode("ascii") + b"\n")
        output.flush()

    def read_commands():
        with open(0, "rb", closefd=False) as commands:
            for line in commands:
                bridge._events.put(("command", line))
        bridge._events.put(("stop",))

    # Epoch seconds let the parent line startup phases up with its own spawn time.
    send(["ready", webview.guilib.renderer, MARKS | {"ready_event": time.time()}])
    Thread(target=read_commands, daemon=True).start()
    while True:
        kind, *data = bridge._events.get()
        if kind == "stop":
            return
        if kind != "command":
            send([kind, *data])
            continue
        try:
            command, *params = json.loads(data[0])
            if command == "open":
                path = Path(params[0]).resolve(strict=True)
                if path.suffix.lower() != ".docx" or not path.is_file():
                    raise ValueError("An existing DOCX is required.")
                source["path"] = path
                window.run_js("window.openDocx()")
            elif command == "render":
                arguments = ", ".join(json.dumps(value) for value in params)
                window.run_js(f"window.renderDocxPage({arguments})")
            else:
                raise ValueError(f"Unknown command: {command}")
        except (OSError, ValueError) as error:
            send(["error", str(error)])


def serve_native(source_path, task):
    guis = {"win32": "edgechromium", "darwin": "cocoa"}
    if sys.platform not in guis:
        raise RuntimeError("The native DOCX renderer supports Windows and macOS.")
    if sys.platform == "win32":
        switches = ("--disable-background-timer-throttling --disable-renderer-backgrounding "
                    "--disable-backgrounding-occluded-windows --disable-features=CalculateNativeWinOcclusion")
        existing = os.environ.get("WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS", "")
        os.environ["WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS"] = f"{existing} {switches}".strip()
    mimetypes.add_type("application/wasm", ".wasm")
    mimetypes.add_type("text/javascript", ".mjs")
    source = {"path": source_path}
    handler = type("ProbeHandler", (Handler,), {"current_source": source})
    with http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(handler, directory=str(ASSET_DIR))) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        bridge = Bridge()
        MARKS["server_up"] = time.time()
        window = webview.create_window(
            "rgPDF WebView probe", f"http://127.0.0.1:{server.server_port}/direct_preview.html",
            hidden=True, js_api=bridge,
        )
        result = 1

        def run():
            nonlocal result
            try:
                MARKS["webview_started"] = time.time()
                renderer = webview.guilib.renderer
                expected = {"win32": "edgechromium", "darwin": "wkwebview"}[sys.platform]
                if renderer != expected or any(name.startswith("PySide6.QtWebEngine") for name in sys.modules):
                    raise RuntimeError(f"Expected the native web view without Qt WebEngine, got {renderer}.")
                task(window, bridge, source)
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


def main():
    return serve_native(None, run_interactive)


if __name__ == "__main__":
    sys.exit(main())
