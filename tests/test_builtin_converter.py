# Copyright (C) 2026 meebox
# SPDX-License-Identifier: AGPL-3.0-only

from __future__ import annotations

import sys
import threading
import time
from pathlib import Path

import pytest

from rgpdf import word_conversion
from rgpdf.word_conversion import (
    ConversionCancelled,
    WordConversionError,
    _OoxmlConverter,
    _cache_path,
    _progress_local,
    available_converters,
    cached_word_pdf,
    set_converter_mode,
)


@pytest.fixture(autouse=True)
def reset_mode(monkeypatch):
    monkeypatch.setattr(word_conversion, "_converter_mode", "auto")
    monkeypatch.setattr(word_conversion, "_builtin_pdf_quality", "high")
    monkeypatch.setattr(word_conversion, "_ooxml_available", lambda: True)
    monkeypatch.setattr(word_conversion, "_libreoffice_executable", lambda: Path("soffice"))


def names() -> list[str]:
    return [name for name, _ in available_converters()]


def test_auto_mode_uses_the_built_in_renderer_last():
    assert names()[-1] == word_conversion.OOXML_NAME
    assert "libreoffice" in names()


def test_office_mode_never_uses_the_built_in_renderer():
    set_converter_mode("office")
    assert "ooxml" not in names()


def test_builtin_mode_uses_only_the_built_in_renderer():
    set_converter_mode("builtin")
    assert names() == [word_conversion.OOXML_NAME]


def test_auto_keeps_office_priority_when_fast_pdf_output_is_selected():
    set_converter_mode("auto", quality="fast")
    assert names()[-2:] == ["libreoffice", word_conversion.OOXML_FAST_NAME]


def test_unknown_mode_falls_back_to_auto():
    set_converter_mode("nonsense")
    assert word_conversion.converter_mode() == "auto"


def test_built_in_renderer_is_skipped_when_unavailable(monkeypatch):
    monkeypatch.setattr(word_conversion, "_ooxml_available", lambda: False)
    set_converter_mode("builtin")
    assert names() == []


def test_cache_lookup_follows_the_selected_mode(tmp_path, monkeypatch):
    monkeypatch.setattr(word_conversion, "_cache_root", lambda: tmp_path / "cache")
    source = tmp_path / "a.docx"
    source.write_bytes(b"docx")
    built_in = _cache_path(source, word_conversion.OOXML_NAME, tmp_path / "cache")
    built_in.parent.mkdir()
    built_in.write_bytes(b"%PDF")

    set_converter_mode("office")
    assert cached_word_pdf(source) is None  # a built-in rendering must not satisfy "Word only"
    set_converter_mode("builtin")
    assert cached_word_pdf(source) == built_in


FAKE_WORKER = r"""
import json, os, sys, time
def send(**m): sys.stdout.write(json.dumps(m) + "\n"); sys.stdout.flush()
if os.environ.get("FAKE_CRASH"):
    sys.stderr.write("boom: no web view"); sys.exit(3)
send(event="ready")
for line in sys.stdin:
    job = json.loads(line)
    if job["source"].endswith("bad.docx"):
        send(event="error", message="cannot render bad.docx"); continue
    send(event="begin", total=3)
    for page in (1, 2, 3):
        if job["source"].endswith("slow.docx"): time.sleep(30)
        send(event="progress", page=page, total=3)
    open(job["destination"], "w").write(str(os.getpid()) + " " + job["quality"])
    send(event="done")
"""


@pytest.fixture
def worker(tmp_path, monkeypatch):
    script = tmp_path / "fake_worker.py"
    script.write_text(FAKE_WORKER)
    converter = _OoxmlConverter()
    monkeypatch.setattr(converter, "_command", lambda: [sys.executable, str(script)])
    yield converter
    converter.close()


def run(converter, tmp_path, name="a.docx", cancel=None, quality="high", progress=None):
    _progress_local.callback = progress
    try:
        out = tmp_path / "out" / (name + ".pdf")
        converter.convert(tmp_path / name, out, cancel, quality)
        return out
    finally:
        _progress_local.callback = None


def test_one_worker_converts_several_documents(worker, tmp_path):
    first = run(worker, tmp_path, "a.docx").read_text().split()[0]
    second = run(worker, tmp_path, "b.docx", quality="fast")
    assert second.read_text().split() == [first, "fast"]  # same process, quality passed through


def test_progress_is_reported_page_by_page(worker, tmp_path):
    seen = []
    run(worker, tmp_path, progress=lambda done, total: seen.append((done, total)))
    assert seen == [(0, -1), (0, 0), (0, 3), (1, 3), (2, 3), (3, 3)]   # -1: starting, 0: loading


def test_render_error_is_reported_and_the_worker_restarts(worker, tmp_path):
    with pytest.raises(WordConversionError, match="cannot render bad.docx"):
        run(worker, tmp_path, "bad.docx")
    assert run(worker, tmp_path, "ok.docx").is_file()


def test_cancel_stops_the_worker_and_raises(worker, tmp_path):
    cancel = threading.Event()
    threading.Timer(1.0, cancel.set).start()
    started = time.monotonic()
    with pytest.raises(ConversionCancelled):
        run(worker, tmp_path, "slow.docx", cancel=cancel)
    assert time.monotonic() - started < 10
    assert worker._process is None
    assert run(worker, tmp_path, "ok.docx").is_file()


def test_worker_crash_reports_stderr(worker, tmp_path, monkeypatch):
    monkeypatch.setenv("FAKE_CRASH", "1")
    with pytest.raises(WordConversionError, match="no web view"):
        run(worker, tmp_path)


def test_idle_worker_is_shut_down(worker, tmp_path, monkeypatch):
    monkeypatch.setattr(_OoxmlConverter, "IDLE_SECONDS", 0.3)
    run(worker, tmp_path)
    assert worker._process is not None
    deadline = time.monotonic() + 5
    while worker._process is not None and time.monotonic() < deadline:
        time.sleep(0.05)
    assert worker._process is None


def test_prestart_overlaps_start_up_with_other_work(worker, tmp_path):
    worker.prestart()
    process = worker._process
    assert process is not None and not worker._ready      # launched, but nobody waited for it
    run(worker, tmp_path, "a.docx")
    assert worker._process is process                      # convert() reused the prestarted process
    assert worker._ready
    worker.prestart()                                      # already running: a no-op
    assert worker._process is process


def test_prestarted_worker_that_crashes_is_reported_by_the_next_convert(worker, tmp_path, monkeypatch):
    monkeypatch.setenv("FAKE_CRASH", "1")
    worker.prestart()
    with pytest.raises(WordConversionError, match="no web view"):
        run(worker, tmp_path)


def test_session_prestarts_only_when_the_built_in_converter_comes_first(monkeypatch):
    started = []
    monkeypatch.setattr(_OoxmlConverter, "prestart", lambda self: started.append(self))
    monkeypatch.setattr(word_conversion, "_word_available", lambda: False, raising=False)
    word_conversion.set_converter_mode("builtin")
    with word_conversion.word_conversion_session(warm_up=True):
        pass
    assert len(started) == 1
    started.clear()
    word_conversion.set_converter_mode("office")
    with word_conversion.word_conversion_session(warm_up=True):
        pass
    with word_conversion.word_conversion_session():
        pass
    assert started == []

def test_worker_embeds_the_page_bitmap_without_recompressing_it(tmp_path):
    import base64
    import zlib

    import pymupdf

    from rgpdf.ooxml_worker import _Bridge

    # 2 x 1 pixels: red, blue (RGB, 8 bit), deflated by the web view
    pixels = bytes([255, 0, 0, 0, 0, 255])
    bridge = _Bridge(None)
    destination = tmp_path / "page.pdf"
    bridge.start_job(destination)
    bridge.page(0, 20, 10, 20, base64.b64encode(zlib.compress(pixels)).decode(), "[]", "rgb-deflate", 2, 1)
    bridge.done("")
    assert bridge.error is None
    document = pymupdf.open(destination)
    xref = document[0].get_images()[0][0]
    assert "FlateDecode" in document.xref_object(xref)
    assert zlib.decompress(document.xref_stream_raw(xref)) == pixels   # compressed exactly once
    pixmap = document[0].get_pixmap(dpi=72)
    assert pixmap.pixel(2, 5)[:3] == (255, 0, 0)
    assert pixmap.pixel(17, 5)[:3] == (0, 0, 255)

def test_worker_command_differs_for_frozen_builds(monkeypatch):
    assert _OoxmlConverter()._command()[1:] == ["-m", "rgpdf.ooxml_worker"]
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    assert _OoxmlConverter()._command()[1:] == ["--ooxml-worker"]


def test_fast_mode_uses_its_own_converter_and_cache(tmp_path, monkeypatch):
    set_converter_mode("builtin-fast")
    assert names() == [word_conversion.OOXML_FAST_NAME]
    monkeypatch.setattr(word_conversion, "_cache_root", lambda: tmp_path / "cache")
    source = tmp_path / "a.docx"
    source.write_bytes(b"docx")
    full = _cache_path(source, word_conversion.OOXML_NAME, tmp_path / "cache")
    full.parent.mkdir()
    full.write_bytes(b"%PDF")
    assert cached_word_pdf(source) is None  # a high-quality rendering is a different cache entry
