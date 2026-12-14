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
from threading import Condition, Event, Lock, Thread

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


def _text_cache_size(document):
    refs = document.character_refs
    size = sys.getsizeof(document) + sys.getsizeof(document.text) + sys.getsizeof(refs)
    for ref in refs:
        size += sys.getsizeof(ref)
        if ref.rectangle is not None:
            # Count repeated coordinate references conservatively.
            size += sys.getsizeof(ref.rectangle) + sum(map(sys.getsizeof, ref.rectangle))
    return size


@dataclass(frozen=True, slots=True)
class PageImage:
    png: bytes
    text: ExtractedDocument | None = None
    dpr: float = 1.0

    def cache_size(self):
        size = sys.getsizeof(self) + sys.getsizeof(self.png) + sys.getsizeof(self.dpr)
        if self.text is not None:
            size += _text_cache_size(self.text)
        return size


@dataclass(frozen=True, slots=True)
class DocxIndex:
    text: ExtractedDocument
    sizes: tuple[tuple[float, float], ...]


class DocxIndexCache:
    """Keep final searchable layout independent of the preview images and query."""

    MAX_BYTES = 32 * 1024 * 1024

    def __init__(self, max_bytes=MAX_BYTES):
        self._max_bytes = max_bytes
        self._bytes = 0
        self._indexes = OrderedDict()
        self._lock = Lock()

    def get(self, key):
        with self._lock:
            entry = self._indexes.get(key)
            if entry is None:
                return None
            self._indexes.move_to_end(key)
            return entry[0]

    def put(self, key, index):
        size = sys.getsizeof(key) + sys.getsizeof(index) + _text_cache_size(index.text)
        size += sys.getsizeof(index.sizes) + sum(
            sys.getsizeof(page) + sum(map(sys.getsizeof, page)) for page in index.sizes
        )
        if size > self._max_bytes:
            return
        with self._lock:
            previous = self._indexes.pop(key, None)
            if previous is not None:
                self._bytes -= previous[1]
            self._indexes[key] = index, size
            self._bytes += size
            while self._bytes > self._max_bytes:
                _, (_, removed) = self._indexes.popitem(last=False)
                self._bytes -= removed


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

    def put(self, identity, page, frame, *, prefetch=False):
        key = (*identity, page)
        size = frame.cache_size() + sys.getsizeof(key)
        if size > self._max_bytes:
            return False
        with self._lock:
            current = self._pages.get(key)
            if prefetch and self._bytes + size - (current[1] if current else 0) > self._max_bytes:
                return False
            if current is not None:
                if current[0].dpr >= frame.dpr:
                    self._pages.move_to_end(key)
                    return True
                self._bytes -= self._pages.pop(key)[1]
            self._pages[key] = (frame, size)
            self._bytes += size
            while self._bytes > self._max_bytes:
                _, (_, removed_size) = self._pages.popitem(last=False)
                self._bytes -= removed_size
            return True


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


def _hit_pages(matches):
    return dict.fromkeys(page for match in matches for page in range(match.start_page, match.end_page + 1))


class DirectDocxRenderer(_OoxmlConverter):
    """Reuse one system WebView per folder tab, loading only the current DOCX."""

    PREFETCH_DPR = 1.5
    PREFETCH_TIMEOUT = 3

    def __init__(self, page_cache=None, index_cache=None):
        super().__init__()
        self._page_cache = page_cache if page_cache is not None else DocxPageCache()
        self._index_cache = index_cache if index_cache is not None else DocxIndexCache()
        self._opened = None
        self._closed = Event()
        self._priority = Condition()
        self._preview_waiters = 0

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
    def _job(self, cancel, *, preview=False, opened=None):
        class Cancellation:
            def is_set(inner):
                return self._closed.is_set() or bool(cancel and cancel.is_set())

        cancellation = Cancellation()
        with self._priority:
            self._preview_waiters += int(preview)
            try:
                while not cancellation.is_set():
                    if (preview or not self._preview_waiters) and self._lock.acquire(blocking=False):
                        break
                    self._priority.wait(timeout=0.05)
                else:
                    raise ConversionCancelled()
            finally:
                if preview:
                    self._preview_waiters -= 1
                    self._priority.notify_all()
        try:
            if cancellation.is_set():
                raise ConversionCancelled()
            if opened is not None and (
                self._opened != opened or self._process is None or self._process.poll() is not None
            ):
                yield None
                return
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
            with self._priority:
                self._priority.notify_all()

    def _receive(self, cancel, timeout=None):
        event, *args = self._next_event(cancel, timeout or self.JOB_TIMEOUT, "DOCX renderer timed out.")
        if event == "error":
            raise WordConversionError(args[0])
        return event, args

    def search(self, path, options, compiled, cancel, early=None, *, confirmed=None):
        from rgpdf.search import find_matches, SearchTimedOut

        cached = self.search_indexed(path, options, compiled, cancel)
        if cached is not None:
            if confirmed is not None:
                confirmed(cached)
            self.prefetch_indexed(cached, cancel)
            return cached

        relative = path.relative_to(options.root)
        source = path.resolve()
        fingerprint = _fingerprint(source)
        identity = (source, fingerprint)
        with self._job(cancel) as cancellation:
            self._send(["open", str(source)])
            request = 0
            partial_pages = []
            pending: tuple[int, int, TextMatch] | None = None
            while True:
                event, args = self._receive(cancellation)
                if event == "complete":
                    pages, _, _, sizes = args
                    self._opened = identity
                    page_runs = json.loads(pages)
                    extracted = extract_pages(page_runs, ignore_line_wraps=options.ignore_line_wraps)
                    sizes = tuple(map(tuple, sizes))
                    native = NativeDocument(source, fingerprint, self, sizes)
                    self._preview_identity(native, cancellation)
                    self._index_cache.put((*identity, options.ignore_line_wraps), DocxIndex(extracted, sizes))
                    matches = find_matches(extracted, compiled, options.regex_timeout_seconds)
                    result = DocumentMatch(path, relative, matches, native=native)
                    hit_pages = iter(_hit_pages(matches))
                    first = next(hit_pages, None)
                    first_ready = first is None or self._prefetch_page(
                        native, identity, first, page_runs[first], cancellation, first=True
                    )
                    break
                if early is None:
                    continue
                if event == "partial":
                    revision, pages, first = args
                    # Partials carry only new pages; keep earlier ones from previous partials.
                    if first > len(partial_pages):
                        continue
                    partial_pages[first:] = json.loads(pages)
                    extracted = extract_pages(partial_pages, ignore_line_wraps=options.ignore_line_wraps)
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

        if confirmed is not None:
            confirmed(result)
        if first_ready:
            self._prefetch_remaining(native, identity, hit_pages, page_runs, cancel)
        return result

    def search_indexed(self, path, options, compiled, cancel):
        from rgpdf.search import find_matches

        if self._closed.is_set() or (cancel and cancel.is_set()):
            raise ConversionCancelled()
        source = path.resolve()
        fingerprint = _fingerprint(source)
        index = self._index_cache.get((source, fingerprint, options.ignore_line_wraps))
        if index is None:
            return None
        matches = find_matches(index.text, compiled, options.regex_timeout_seconds)
        if _fingerprint(source) != fingerprint:
            return None
        native = NativeDocument(source, fingerprint, self, index.sizes)
        return DocumentMatch(path, path.relative_to(options.root), matches, native=native)

    def prefetch_indexed(self, result, cancel):
        """Prepare new hits after indexed results are published."""
        if not result.matches:
            return
        native = result.native
        pages = _hit_pages(result.matches)
        try:
            identity = self._preview_identity(native, cancel)
            cached = self._page_cache.get(identity, pages)
            missing = [page for page in pages if page not in cached]
            if missing:
                self._prefetch_remaining(native, identity, missing, None, cancel)
        except (WordConversionError, OSError, ValueError):
            # A preview failure cannot retract results already found in the index.
            return

    def _prefetch_remaining(self, native, identity, pages, page_runs, cancel):
        # Yield to interactive requests between pages while the confirmed layout is open.
        may_open = page_runs is None
        for page in pages:
            with self._job(cancel, opened=None if may_open else identity) as cancellation:
                if cancellation is None:
                    break
                if self._page_cache.get(identity, (page,)):
                    continue
                if may_open:
                    self._preview_identity(native, cancellation)
                    if self._opened != identity:
                        runs, *_ = self._open_document(identity, cancellation)
                        page_runs = json.loads(runs)
                    may_open = False
                text_runs = None if page_runs is None else page_runs[page]
                if not self._prefetch_page(native, identity, page, text_runs, cancellation):
                    break

    def _prefetch_page(self, document, identity, page, runs, cancel, *, first=False):
        try:
            self._preview_identity(document, cancel)
            if self._page_cache.get(identity, (page,)):
                return True
            text = None if runs is None else extract_pages([runs])
            frame = self._render_page(page, self.PREFETCH_DPR, cancel, text=text,
                                      timeout=self.PREFETCH_TIMEOUT)
            self._preview_identity(document, cancel)
            return self._page_cache.put(identity, page, frame, prefetch=not first)
        except (WordConversionError, OSError, ValueError):
            self._terminate()
            return False

    def _open_document(self, identity, cancel):
        self._send(["open", str(identity[0])])
        while True:
            event, args = self._receive(cancel)
            if event == "complete":
                self._opened = identity
                return args

    def _render_page(self, page, dpr, cancel, *, text=None, timeout=None):
        self._send(["render", page, dpr, None, None, text is None])
        while True:
            event, args = self._receive(cancel, timeout)
            if event == "rendered" and args[0] == page:
                _, encoded, _, runs = args
                if text is None:
                    text = extract_pages(json.loads(runs))
                return PageImage(b64decode(encoded), text, dpr)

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
        with self._job(cancel, preview=True) as cancellation:
            self._preview_identity(document, cancellation)
            rendered.update(self._page_cache.get(identity, pages, dpr))
            missing = [page for page in pages if page not in rendered]
            if not missing:
                return rendered
            if self._opened != identity:
                self._open_document(identity, cancellation)
            for page in missing:
                if cancellation.is_set():
                    break
                # Read a snapshot already in flight even if the selection changes.
                frame = self._render_page(page, dpr, self._closed)
                self._preview_identity(document, self._closed)
                self._page_cache.put(identity, page, frame)
                rendered[page] = frame
        if len(rendered) != len(pages):
            raise ConversionCancelled()
        return rendered
