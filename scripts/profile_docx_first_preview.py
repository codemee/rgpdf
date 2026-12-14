# Copyright (C) 2026 meebox
# SPDX-License-Identifier: AGPL-3.0-only
"""Time each phase between a first DOCX search and its first visible preview.

Phases (all relative to the start of ``DirectDocxRenderer.search``):
  spawn      worker process created
  ready      WebView2 initialised and the page script reported ready
  open-sent  the open command written to the worker
  JS marks   fetch / load / partial layout / text collection / render inside the page
  early      the provisional match reached the UI callback (first preview available)
  complete   final layout and text finished

Run: uv run python scripts/profile_docx_first_preview.py [--source X.docx] [--query Q]
Without --source a large synthetic document is generated in a temporary folder.
"""

import argparse
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import time
from zipfile import ZIP_DEFLATED, ZipFile

from rgpdf.direct_docx import DirectDocxRenderer
from rgpdf.models import SearchOptions
from rgpdf.search import compile_pattern

SENTENCE = ("The quick brown fox jumps over the lazy dog while 研究人員逐段檢查大型文件的版面與文字座標。 ")


def make_docx(path, paragraphs, needle, needle_at):
    body = []
    for index in range(paragraphs):
        text = SENTENCE * 6
        if index == needle_at:
            text += needle
        body.append(f'<w:p><w:r><w:t xml:space="preserve">{index} {text}</w:t></w:r></w:p>')
    document = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'
        + "".join(body) + '<w:sectPr><w:pgSz w:w="11906" w:h="16838"/>'
        '<w:pgMar w:top="1440" w:right="1440" w:bottom="1440" w:left="1440" w:header="708" w:footer="708" w:gutter="0"/>'
        '</w:sectPr></w:body></w:document>'
    )
    with ZipFile(path, "w", ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml",
            '<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>')
        archive.writestr("_rels/.rels",
            '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>')
        archive.writestr("word/document.xml", document)


class Timed(DirectDocxRenderer):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.t0 = time.perf_counter()
        self.log = []

    def stamp(self, label, detail=""):
        self.log.append(((time.perf_counter() - self.t0) * 1000, label, detail))

    def _spawn(self):
        self.spawn_epoch = time.time()
        self.stamp("spawn")
        super()._spawn()

    def _send(self, job):
        self.stamp("send", json.dumps(job)[:60] if isinstance(job, list) else "")
        super()._send(job)

    def _next_event(self, cancel, timeout, message):
        event = super()._next_event(cancel, timeout, message)
        kind = event[0] if isinstance(event, list) else event.get("event")
        detail = ""
        if kind == "trace":
            kind, detail = f"js:{event[1]}", event[2]
        elif kind == "ready" and len(event) > 2:
            marks = sorted(event[2].items(), key=lambda item: item[1])
            detail = " ".join(f"{name}={(value - self.spawn_epoch) * 1000:.0f}" for name, value in marks)
        elif kind in {"partial", "complete"}:
            detail = f"{len(event[2] if kind == 'partial' else event[1]) / 1e6:.2f} MB json"
        self.stamp(kind, detail)
        return event


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path)
    parser.add_argument("--query", default="needle_xyz")
    parser.add_argument("--paragraphs", type=int, default=6000)
    parser.add_argument("--needle-at", type=float, default=0.05, help="Hit position as a fraction of the document.")
    parser.add_argument("--runs", type=int, default=1)
    parser.add_argument("--prestart", type=float, help="Prestart the worker, then wait this many seconds.")
    args = parser.parse_args()
    os.environ["RGPDF_DOCX_TRACE"] = "1"

    with TemporaryDirectory(prefix="rgpdf-profile-") as directory:
        source = args.source
        if source is None:
            source = Path(directory) / "large.docx"
            make_docx(source, args.paragraphs, args.query, int(args.paragraphs * args.needle_at))
        source = source.resolve(strict=True)
        options = SearchOptions(source.parent, args.query)
        for run in range(args.runs):
            renderer = Timed()
            early = []

            def on_early(match):
                renderer.stamp("EARLY-PREVIEW", f"page {match.matches[0].start_page + 1}")
                early.append(match)

            try:
                if args.prestart is not None:
                    renderer.prestart()  # what the folder tab does when the search starts
                    time.sleep(args.prestart)  # stands in for the folder screening time
                    renderer.stamp("search-begins")
                result = renderer.search(source, options, compile_pattern(options), None, on_early)
                renderer.stamp("search-returned", f"{result.native.page_count} pages, {len(result.matches)} matches")
            finally:
                renderer.close()
            print(f"\n=== run {run + 1}: {source.name} ({source.stat().st_size / 1e6:.2f} MB) ===")
            previous = 0
            for at, label, detail in renderer.log:
                print(f"{at:9.0f} ms  (+{at - previous:7.0f})  {label:18} {detail}")
                previous = at


if __name__ == "__main__":
    main()
