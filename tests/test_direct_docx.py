from threading import Event
from types import SimpleNamespace

import pymupdf as fitz
import pytest

from rgpdf import direct_docx
from rgpdf.models import DocumentMatch, SearchOptions, TextMatch
from rgpdf.search import search_folder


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
