# Copyright (C) 2026 meebox
# SPDX-License-Identifier: AGPL-3.0-only
"""Verify progressive DOCX search and rendering in the system web view."""

import argparse
import base64
import json
import sys
from pathlib import Path
from time import perf_counter

import webview

from rgpdf.direct_docx_text import extract_pages
from rgpdf.direct_docx_worker import run_interactive, serve_native
from rgpdf.models import SearchOptions
from rgpdf.search import compile_pattern, find_matches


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
            pages, layout_ms, runs_ms, _sizes = data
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
    parser.add_argument("docx", type=Path, nargs="?")
    parser.add_argument("pattern", nargs="?")
    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker:
        return serve_native(None, run_interactive)
    if not args.docx or not args.pattern or not args.docx.is_file() or args.docx.suffix.lower() != ".docx":
        parser.error("Provide an existing DOCX with a search term on an early page.")
    source = args.docx.resolve()

    def probe(window, bridge, _source):
        print(f"Renderer: {webview.guilib.renderer}", flush=True)
        verify(window, bridge, SearchOptions(source.parent, args.pattern))

    return serve_native(source, probe)


if __name__ == "__main__":
    sys.exit(main())
