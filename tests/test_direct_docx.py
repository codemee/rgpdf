from collections import deque
from contextlib import contextmanager
from threading import Event
from types import SimpleNamespace

import pymupdf as fitz
import pytest
from PySide6.QtCore import QBuffer, QIODevice
from PySide6.QtGui import QImage

from rgpdf import direct_docx
from rgpdf.models import DocumentMatch, SearchOptions, TextMatch
from rgpdf.preview import PreviewRenderWorker
from rgpdf.search import search_folder
from rgpdf.word_conversion import WordConversionError


@pytest.mark.parametrize(
    ("mode", "office_installed", "expected"),
    [
        ("auto", True, False),
        ("auto", False, True),
        ("office", True, False),
        ("builtin", True, True),
        ("builtin-fast", True, True),
    ],
)
def test_direct_docx_respects_office_priority(monkeypatch, mode, office_installed, expected):
    monkeypatch.setattr(direct_docx, "sys", SimpleNamespace(platform="win32"))
    monkeypatch.setattr(direct_docx, "_ooxml_available", lambda: True)
    monkeypatch.setattr(direct_docx, "converter_mode", lambda: mode)
    monkeypatch.setattr(direct_docx, "office_converter_available", lambda: office_installed)
    assert direct_docx.direct_docx_available() is expected


def test_direct_docx_does_not_use_pdf_cache_or_hold_up_ready_pdf(tmp_path, monkeypatch):
    word = tmp_path / "a.docx"
    word.touch()
    pdf = tmp_path / "b.pdf"
    with fitz.open() as document:
        document.new_page().insert_text((72, 72), "needle")
        document.save(pdf)

    def reject_conversion(*_):
        raise AssertionError("Direct DOCX must bypass PDF conversion and its cache")

    class ConversionService:
        submit = reject_conversion

    pdf_found = Event()
    match = TextMatch("needle", "needle", 0, 6, 0, 0, ())
    native = object()

    class NativeRenderer:
        def search(self, path, options, compiled, cancel, early):
            assert pdf_found.wait(5), "DOCX layout blocked the ready PDF"
            return DocumentMatch(path, path.relative_to(options.root), (match,), native=native)

    monkeypatch.setattr("rgpdf.search.cached_word_pdf", reject_conversion)
    monkeypatch.setattr("rgpdf.search.word_may_match", lambda *_: True)
    report = search_folder(
        SearchOptions(tmp_path, "needle", search_scope="all"),
        paths=[word, pdf],
        conversion_service=ConversionService(),
        direct_renderer=NativeRenderer(),
        document_found=lambda doc: pdf_found.set() if doc.path == pdf else None,
    )
    assert not report.warnings
    assert [doc.path for doc in report.documents] == [pdf, word]
    assert report.documents[-1].native is native


def test_docx_page_cache_evicts_the_least_recently_used_page(tmp_path):
    cache = direct_docx.DocxPageCache(max_bytes=10 * 1024)
    identity = (tmp_path / "sample.docx", (1, 2))
    frame = direct_docx.PageImage(b"x" * 4096)
    cache.put(identity, 0, frame)
    cache.put(identity, 1, frame)
    assert cache.get(identity, [0]) == {0: frame}
    cache.put(identity, 2, frame)
    assert cache.get(identity, [0, 1, 2]) == {0: frame, 2: frame}


def test_revisiting_docx_pages_skips_layout_and_keeps_the_sharpest_frame(tmp_path, monkeypatch):
    renderer = direct_docx.DirectDocxRenderer()
    events = deque()
    requests = []

    @contextmanager
    def job(_cancel):
        yield Event()

    def send(command):
        requests.append(command)
        if command[0] == "open":
            events.append(("complete", []))
        else:
            events.append(("rendered", [command[1], "aW1hZ2U=", 0, "[[]]"]))

    monkeypatch.setattr(renderer, "_job", job)
    monkeypatch.setattr(renderer, "_send", send)
    monkeypatch.setattr(renderer, "_receive", lambda _: events.popleft())

    def document(name):
        path = tmp_path / name
        path.write_bytes(b"docx")
        return direct_docx.NativeDocument(path, direct_docx._fingerprint(path), renderer)

    a, b = document("a.docx"), document("b.docx")
    first = a.render([0], 1.0, None)[0]
    b.render([0], 1.0, None)
    assert a.render([0], 1.0, None)[0] is first
    assert [command[0] for command in requests] == ["open", "render", "open", "render"]

    sharper = a.render([0], 2.0, None)[0]
    assert sharper.dpr == 2.0
    assert a.render([0], 1.0, None)[0] is sharper
    assert [command[0] for command in requests[-2:]] == ["open", "render"]
    a.path.write_bytes(b"edited docx")
    with pytest.raises(WordConversionError, match="changed"):
        a.render([0], 1.0, None)


def test_zoom_in_displays_cached_frame_before_requesting_a_sharper_one(qapp, tmp_path):
    image = QImage(20, 20, QImage.Format.Format_RGB32)
    image.fill(0xFFFFFFFF)
    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    assert image.save(buffer, "PNG")
    cached = direct_docx.PageImage(bytes(buffer.data()))
    events = []

    class Native:
        provisional = None
        sizes = ((20, 20),)
        page_count = 1

        def cached_pages(self, _pages, _cancel):
            return {0: cached}

        def render(self, _pages, dpr, _cancel):
            events.append(("render", dpr))
            return {0: cached}

    match = TextMatch("test", "test", 0, 4, 0, 0, ())
    worker = PreviewRenderWorker(
        1, tmp_path / "a.docx", 0, match, 2.0, False, False, 100, 100, "#ffff00", native=Native(),
    )
    worker.signals.cached.connect(lambda *_: events.append("cached"))
    worker.signals.finished.connect(lambda *_: events.append("finished"))
    worker.run()
    assert events == ["cached", ("render", 2.0), "finished"]
