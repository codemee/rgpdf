# Copyright (C) 2026 meebox
# SPDX-License-Identifier: AGPL-3.0-only
"""Search and preview DOCX layout in memory using the system WebView."""

from base64 import b64decode
from collections import OrderedDict
from contextlib import contextmanager
from dataclasses import dataclass
import json
from pathlib import Path
import subprocess
import sys
from threading import Event, Lock, Thread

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
    dpr: float = 1.0

    def cache_size(self):
        size = sys.getsizeof(self) + sys.getsizeof(self.png) + sys.getsizeof(self.dpr)
        if self.text is not None:
            refs = self.text.character_refs
            size += sys.getsizeof(self.text) + sys.getsizeof(self.text.text) + sys.getsizeof(refs)
            for ref in refs:
                size += sys.getsizeof(ref)
                if ref.rectangle is not None:
                    # Count repeated coordinate references conservatively.
                    size += sys.getsizeof(ref.rectangle) + sum(map(sys.getsizeof, ref.rectangle))
        return size


class DocxPageCache:
    """Size-limited LRU of unmarked page images and selectable text."""

    MAX_BYTES = 64 * 1024 * 1024

    def __init__(self, max_bytes=MAX_BYTES):
        self._max_bytes = max_bytes
        self._bytes = 0
        self._pages = OrderedDict()
        self._lock = Lock()

    def get(self, identity, pages, dpr=0):
        hits = {}
        with self._lock:
            for page in pages:
                key = (*identity, page)
                entry = self._pages.get(key)
                if entry is not None and entry[0].dpr >= dpr:
                    hits[page] = entry[0]
                    self._pages.move_to_end(key)
        return hits

    def put(self, identity, page, frame):
        key = (*identity, page)
        size = frame.cache_size() + sys.getsizeof(key)
        if size > self._max_bytes:
            return
        with self._lock:
            current = self._pages.get(key)
            if current is not None:
                if current[0].dpr >= frame.dpr:
                    self._pages.move_to_end(key)
                    return
                self._bytes -= self._pages.pop(key)[1]
            self._pages[key] = (frame, size)
            self._bytes += size
            while self._bytes > self._max_bytes:
                _, (_, removed_size) = self._pages.popitem(last=False)
                self._bytes -= removed_size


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

    def cached_pages(self, pages, cancel):
        return self.renderer.cached_pages(self, pages, cancel)


def _fingerprint(path: Path):
    stat = path.stat()
    return stat.st_size, stat.st_mtime_ns


class DirectDocxRenderer(_OoxmlConverter):
    """Reuse one system WebView per folder tab, loading only the current DOCX."""

    def __init__(self, page_cache=None):
        super().__init__()
        self._page_cache = page_cache if page_cache is not None else DocxPageCache()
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

    def _preview_identity(self, document, cancel):
        if self._closed.is_set() or (cancel and cancel.is_set()):
            raise ConversionCancelled()
        if _fingerprint(document.path) != document.fingerprint:
            raise WordConversionError("The DOCX has changed. Search again to update the preview.")
        return document.path, document.fingerprint

    def cached_pages(self, document, pages, cancel):
        return self._page_cache.get(self._preview_identity(document, cancel), pages)

    def render(self, document, pages, dpr, cancel):
        pages = tuple(pages)
        identity = self._preview_identity(document, cancel)
        rendered = self._page_cache.get(identity, pages, dpr)
        if len(rendered) == len(pages):
            return rendered
        with self._job(cancel) as cancellation:
            self._preview_identity(document, cancellation)
            rendered.update(self._page_cache.get(identity, pages, dpr))
            missing = [page for page in pages if page not in rendered]
            if not missing:
                return rendered
            if self._opened != identity:
                self._send(["open", str(document.path)])
                while self._receive(cancellation)[0] != "complete":
                    pass
                self._opened = identity
            generated = {}
            for page in missing:
                self._send(["render", page, dpr, None, None, True])
                while True:
                    event, args = self._receive(cancellation)
                    if event == "rendered" and args[0] == page:
                        _, encoded, _, runs = args
                        generated[page] = PageImage(b64decode(encoded), extract_pages(json.loads(runs)), dpr)
                        break
            self._preview_identity(document, cancellation)
            for page, frame in generated.items():
                self._page_cache.put(identity, page, frame)
            rendered.update(generated)
            return rendered
