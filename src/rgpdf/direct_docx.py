# Copyright (C) 2026 meebox
# SPDX-License-Identifier: AGPL-3.0-only
"""Search and preview DOCX layout in memory using the system WebView."""

from base64 import b64decode
from contextlib import contextmanager
from dataclasses import dataclass
import json
from pathlib import Path
import subprocess
import sys
from threading import Event, Thread

from rgpdf.direct_docx_text import extract_pages
from rgpdf.models import DocumentMatch, ExtractedDocument, TextMatch
from rgpdf.word_conversion import (
    ConversionCancelled, WordConversionError, _OoxmlConverter, _ooxml_available, converter_mode,
    office_converter_available,
)


def direct_docx_available():
    if sys.platform not in {"win32", "darwin"} or not _ooxml_available():
        return False
    mode = converter_mode()
    return mode in {"builtin", "builtin-fast"} or (mode == "auto" and not office_converter_available())


@dataclass(frozen=True, slots=True)
class PageImage:
    png: bytes
    text: ExtractedDocument | None = None


@dataclass(frozen=True, slots=True)
class NativeDocument:
    path: Path
    fingerprint: tuple[int, int]
    renderer: "DirectDocxRenderer"
    sizes: tuple[tuple[float, float], ...] = ()
    provisional: tuple[int, PageImage] | None = None

    @property
    def page_count(self):
        return len(self.sizes) if self.provisional is None else self.provisional[0] + 1

    def render(self, pages, dpr, cancel):
        if self.provisional is not None:
            page, image = self.provisional
            return {page: image}
        return self.renderer.render(self, pages, dpr, cancel)


def _fingerprint(path: Path):
    stat = path.stat()
    return stat.st_size, stat.st_mtime_ns


class DirectDocxRenderer(_OoxmlConverter):
    """Reuse one system WebView per folder tab, loading only the current DOCX."""

    def __init__(self):
        super().__init__()
        self._opened = None
        self._closed = Event()

    def _command(self):
        if getattr(sys, "frozen", False):
            return [sys.executable, "--direct-docx-worker"]
        return [sys.executable, "-m", "rgpdf.direct_docx_worker"]

    def _terminate(self):
        self._opened = None
        if self._process is not None and self._process.poll() is None:
            try:
                self._process.stdin.close()
                self._process.wait(timeout=4)
            except (OSError, ValueError, subprocess.TimeoutExpired):
                pass
        super()._terminate()

    def dispose(self):
        # Active operations see the flag in the reader loop and release the lock.
        self._closed.set()
        if self._process is not None:
            Thread(target=self.close, name="rgpdf-docx-close", daemon=True).start()

    @contextmanager
    def _job(self, cancel):
        class Cancellation:
            def is_set(inner):
                return self._closed.is_set() or bool(cancel and cancel.is_set())

        cancellation = Cancellation()
        while not self._lock.acquire(timeout=0.05):
            if cancellation.is_set():
                raise ConversionCancelled()
        try:
            if cancellation.is_set():
                raise ConversionCancelled()
            self._busy = True
            self._cancel_idle_timer()
            if self._process is None or self._process.poll() is not None:
                self._terminate()
                self._spawn()
            if not self._ready:
                event, *_ = self._next_event(cancellation, self.START_TIMEOUT, "DOCX renderer did not start in time.")
                if event != "ready":
                    raise WordConversionError("DOCX renderer failed to start.")
                self._ready = True
            yield cancellation
        except BaseException:
            self._terminate()
            raise
        finally:
            self._busy = False
            if self._closed.is_set():
                self._terminate()
            elif self._process is not None:
                self._schedule_idle_close()
            self._lock.release()

    def _receive(self, cancel):
        event, *args = self._next_event(cancel, self.JOB_TIMEOUT, "DOCX renderer timed out.")
        if event == "error":
            raise WordConversionError(args[0])
        return event, args

    def search(self, path, options, compiled, cancel, early=None):
        from rgpdf.search import find_matches, SearchTimedOut

        relative = path.relative_to(options.root)
        source = path.resolve()
        fingerprint = _fingerprint(source)
        identity = (source, fingerprint)
        with self._job(cancel) as cancellation:
            self._send(["open", str(source)])
            request = 0
            pending: tuple[int, int, TextMatch] | None = None
            while True:
                event, args = self._receive(cancellation)
                if event == "complete":
                    pages, _, _, sizes = args
                    self._opened = identity
                    extracted = extract_pages(json.loads(pages), ignore_line_wraps=options.ignore_line_wraps)
                    matches = find_matches(extracted, compiled, options.regex_timeout_seconds)
                    native = NativeDocument(source, fingerprint, self, tuple(map(tuple, sizes)))
                    return DocumentMatch(path, relative, matches, native=native)
                if early is None:
                    continue
                if event == "partial":
                    revision, pages = args
                    extracted = extract_pages(json.loads(pages), ignore_line_wraps=options.ignore_line_wraps)
                    try:
                        matches = find_matches(extracted, compiled, options.regex_timeout_seconds, first_only=True)
                    except SearchTimedOut:
                        continue
                    if matches:
                        match = matches[0]
                        request += 1
                        pending = (revision, request, match)
                        self._send(["render", match.start_page, 1.5, revision, request])
                elif event == "image" and pending and tuple(args[:2]) == pending[:2]:
                    match = pending[2]
                    frame = PageImage(b64decode(args[2]))
                    native = NativeDocument(source, fingerprint, self, provisional=(match.start_page, frame))
                    early(DocumentMatch(path, relative, (match,), native=native))
                    early = None

    def render(self, document, pages, dpr, cancel):
        with self._job(cancel) as cancellation:
            if _fingerprint(document.path) != document.fingerprint:
                raise WordConversionError("The DOCX has changed. Search again to update the preview.")
            identity = (document.path, document.fingerprint)
            if self._opened != identity:
                self._send(["open", str(document.path)])
                while self._receive(cancellation)[0] != "complete":
                    pass
                self._opened = identity
            rendered = {}
            for page in pages:
                self._send(["render", page, dpr, None, None, True])
                while True:
                    event, args = self._receive(cancellation)
                    if event == "rendered" and args[0] == page:
                        _, encoded, _, runs = args
                        rendered[page] = PageImage(b64decode(encoded), extract_pages(json.loads(runs)))
                        break
            return rendered
