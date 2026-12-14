# Copyright (C) 2026 meebox
# SPDX-License-Identifier: AGPL-3.0-only

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from queue import Empty, Queue
from threading import Event


class WordConversionError(RuntimeError):
    """Raised when no available renderer can convert a Word document."""


class ConversionCancelled(RuntimeError):
    """Raised when cancellation is requested during conversion."""


Converter = tuple[str, Callable[[Path, Path, Event | None], None]]
CACHE_FORMAT_VERSION = "1"
CACHE_MAX_AGE_DAYS = 30
CACHE_MAX_BYTES = 500 * 1024 * 1024


@dataclass(frozen=True, slots=True)
class CacheCleanupResult:
    removed_files: int = 0
    removed_bytes: int = 0
    failed_files: int = 0


def _cache_root() -> Path:
    if sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
        return base / "rgpdf" / "cache" / "documents"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Caches" / "rgpdf" / "documents"
    base = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache"))
    return base / "rgpdf" / "documents"


def _libreoffice_executable() -> Path | None:
    command = shutil.which("soffice") or shutil.which("libreoffice")
    if command:
        return Path(command)

    candidates: list[Path] = []
    if sys.platform == "win32":
        for variable in ("PROGRAMFILES", "PROGRAMFILES(X86)"):
            if root := os.environ.get(variable):
                candidates.append(Path(root) / "LibreOffice" / "program" / "soffice.exe")
    elif sys.platform == "darwin":
        candidates.append(Path("/Applications/LibreOffice.app/Contents/MacOS/soffice"))
    return next((path for path in candidates if path.is_file()), None)


def office_converter_available() -> bool:
    if sys.platform == "win32":
        import winreg

        # pywin32 can be installed even when Word itself is absent.
        try:
            with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, r"Word.Application\CLSID") as key:
                if winreg.QueryValueEx(key, None)[0]:
                    return True
        except OSError:
            pass
    return _libreoffice_executable() is not None


class _WordConverter:
    """Own a lazy Word application on the calling search thread."""

    def __init__(self) -> None:
        self.application = None
        self.pythoncom = None

    def __call__(self, source: Path, destination: Path, cancel_event: Event | None) -> None:
        if cancel_event and cancel_event.is_set():
            raise ConversionCancelled("Word conversion was cancelled.")
        if self.application is None:
            import pythoncom
            import win32com.client

            pythoncom.CoInitialize()
            self.pythoncom = pythoncom
            try:
                self.application = win32com.client.DispatchEx("Word.Application")
                self.application.Visible = False
                self.application.DisplayAlerts = 0
                # Never run macros or update external links in searched documents.
                self.application.AutomationSecurity = 3
                self.application.Options.UpdateLinksAtOpen = False
            except Exception:
                self.close()
                raise
        document = None
        try:
            document = self.application.Documents.Open(
                FileName=str(source.resolve()),
                ConfirmConversions=False,
                ReadOnly=True,
                AddToRecentFiles=False,
                Revert=False,
                NoEncodingDialog=True,
            )
            if cancel_event and cancel_event.is_set():
                raise ConversionCancelled("Word conversion was cancelled.")
            document.ExportAsFixedFormat(
                OutputFileName=str(destination.resolve()),
                ExportFormat=17,  # wdExportFormatPDF
                OpenAfterExport=False,
            )
        finally:
            if document is not None:
                document.Close(SaveChanges=0)

    def close(self) -> None:
        application, self.application = self.application, None
        pythoncom, self.pythoncom = self.pythoncom, None
        try:
            if application is not None:
                application.Quit(SaveChanges=0)
        finally:
            if pythoncom is not None:
                pythoncom.CoUninitialize()


def _word_to_pdf(source: Path, destination: Path, cancel_event: Event | None) -> None:
    converter = _WordConverter()
    try:
        converter(source, destination, cancel_event)
    finally:
        converter.close()


@contextmanager
def word_conversion_session(warm_up: bool = False) -> Iterator[list[Converter]]:
    """Reuse one Word application per search, without starting it on cache hits.

    With `warm_up` the built-in converter's process is started right away when it would be the
    first choice, so its ~5 s start-up overlaps with the search instead of delaying the first file.
    """
    word = _WordConverter()
    builtin = _OoxmlConverter()
    shared = {
        _word_to_pdf: word,
        _ooxml_to_pdf: lambda source, destination, cancel: builtin.convert(source, destination, cancel, "high"),
        _ooxml_fast_to_pdf: lambda source, destination, cancel: builtin.convert(source, destination, cancel, "fast"),
    }
    try:
        converters = [(name, shared.get(convert, convert)) for name, convert in available_converters()]
        if warm_up and converters and converters[0][0] in (OOXML_NAME, OOXML_FAST_NAME):
            builtin.prestart()
        yield converters
    finally:
        word.close()
        builtin.close()


def _libreoffice_to_pdf(source: Path, destination: Path, cancel_event: Event | None) -> None:
    executable = _libreoffice_executable()
    if executable is None:
        raise WordConversionError("LibreOffice was not found.")

    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="lo-profile-", dir=destination.parent) as profile_name:
        profile_uri = Path(profile_name).resolve().as_uri()
        command = [
            str(executable),
            "--headless",
            "--nologo",
            "--nodefault",
            "--nofirststartwizard",
            f"-env:UserInstallation={profile_uri}",
            "--convert-to",
            "pdf:writer_pdf_Export",
            "--outdir",
            str(destination.parent),
            str(source.resolve()),
        ]
        creationflags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
        process = subprocess.Popen(
            command,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            creationflags=creationflags,
        )
        deadline = time.monotonic() + 120
        while process.poll() is None:
            if cancel_event and cancel_event.is_set():
                process.kill()
                process.communicate()
                raise ConversionCancelled("Word conversion was cancelled.")
            if time.monotonic() >= deadline:
                process.kill()
                process.communicate()
                raise WordConversionError("LibreOffice conversion timed out.")
            time.sleep(0.1)
        stdout, stderr = process.communicate()
        if process.returncode:
            detail = (stderr or stdout).strip()
            raise WordConversionError(detail or "LibreOffice conversion failed.")

        generated = destination.parent / f"{source.stem}.pdf"
        if not generated.is_file():
            raise WordConversionError("LibreOffice did not produce a PDF file.")
        if generated != destination:
            generated.replace(destination)


_progress_local = threading.local()


class _OoxmlConverter:
    """A long-lived child process that converts documents one after another.

    The web view starts once and is reused for every document of a search; it is shut
    down after a period without work so an idle application holds no extra process.
    """

    IDLE_SECONDS = 90
    START_TIMEOUT = 120
    JOB_TIMEOUT = 900

    def __init__(self) -> None:
        self._process: subprocess.Popen | None = None
        self._events: Queue = Queue()
        self._stderr = None
        self._lock = threading.RLock()
        self._busy = False
        self._idle_timer: threading.Timer | None = None
        self._ready = False

    def convert(
        self, source: Path, destination: Path, cancel_event: Event | None, quality: str = "high"
    ) -> None:
        progress = getattr(_progress_local, "callback", None)
        with self._lock:
            self._busy = True
            self._cancel_idle_timer()
            try:
                if progress:  # total -1: starting the worker, 0: loading the document, then 1..n: pages
                    progress(0, 0 if self._ready else -1)
                self._ensure_started(cancel_event)
                if progress and self._ready:
                    progress(0, 0)
                destination.parent.mkdir(parents=True, exist_ok=True)
                self._send({"source": str(source.resolve()), "destination": str(destination.resolve()),
                            "quality": quality})
                self._wait_for_result(cancel_event, progress)
            except BaseException:
                self._terminate()  # never reuse a worker in an unknown state
                raise
            finally:
                self._busy = False
                if self._process is not None:
                    self._schedule_idle_close()

    def prestart(self, idle_seconds: float | None = None) -> None:
        """Launch the worker without waiting for it; the first convert() then only waits for what is left.

        `idle_seconds` overrides how long the unused worker is kept before it shuts down again.
        """
        with self._lock:
            if self._busy or (self._process is not None and self._process.poll() is None):
                return
            try:
                self._spawn()
            except OSError:
                return  # convert() will report the failure
            self._schedule_idle_close(idle_seconds)

    def close(self) -> None:
        with self._lock:
            self._cancel_idle_timer()
            self._terminate()

    # --- process management ---
    def _command(self) -> list[str]:
        if getattr(sys, "frozen", False):
            return [sys.executable, "--ooxml-worker"]
        return [sys.executable, "-m", "rgpdf.ooxml_worker"]

    def _ensure_started(self, cancel_event: Event | None) -> None:
        if self._process is None or self._process.poll() is not None:
            self._terminate()
            self._spawn()
        if self._ready:
            return
        event = self._next_event(cancel_event, self.START_TIMEOUT, "Built-in converter did not start in time.")
        if event.get("event") != "ready":
            raise WordConversionError(event.get("message") or "Built-in converter failed to start.")
        self._ready = True

    def _spawn(self) -> None:
        self._ready = False
        self._events = Queue()
        self._stderr = tempfile.TemporaryFile()
        self._process = subprocess.Popen(
            self._command(),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=self._stderr,
            creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0,
        )
        threading.Thread(
            target=self._read_events, args=(self._process, self._events), name="rgpdf-ooxml-reader", daemon=True
        ).start()

    @staticmethod
    def _read_events(process: subprocess.Popen, events: Queue) -> None:
        try:
            for raw in process.stdout:
                try:
                    events.put(json.loads(raw))
                except ValueError:
                    continue
        finally:
            events.put(None)  # EOF: the worker exited

    def _send(self, job: dict) -> None:
        try:
            self._process.stdin.write(json.dumps(job).encode("utf-8") + b"\n")
            self._process.stdin.flush()
        except OSError as exc:
            raise WordConversionError(self._failure_detail() or str(exc)) from exc

    def _next_event(self, cancel_event: Event | None, timeout: float, message: str) -> dict:
        deadline = time.monotonic() + timeout
        while True:
            if cancel_event and cancel_event.is_set():
                raise ConversionCancelled("Word conversion was cancelled.")
            if time.monotonic() >= deadline:
                raise WordConversionError(message)
            try:
                event = self._events.get(timeout=0.1)
            except Empty:
                continue
            if event is None:
                raise WordConversionError(self._failure_detail() or "Built-in converter stopped unexpectedly.")
            return event

    def _wait_for_result(self, cancel_event: Event | None, progress) -> None:
        total = 0
        while True:
            event = self._next_event(cancel_event, self.JOB_TIMEOUT, "Built-in converter timed out.")
            kind = event.get("event")
            if kind == "begin":
                total = event.get("total", 0)
                if progress:
                    progress(0, total)
            elif kind == "progress":
                if progress:
                    progress(event.get("page", 0), event.get("total", total))
            elif kind == "done":
                return
            elif kind == "error":
                raise WordConversionError(event.get("message") or "Built-in converter failed.")

    def _failure_detail(self) -> str:
        if self._stderr is None:
            return ""
        try:
            self._stderr.seek(0)
            return self._stderr.read().decode("utf-8", "replace").strip()[-800:]
        except (OSError, ValueError):
            return ""

    def _terminate(self) -> None:
        process, self._process = self._process, None
        self._ready = False
        if process is not None:
            try:
                if process.stdin:
                    process.stdin.close()
            except OSError:
                pass
            if process.poll() is None:
                process.kill()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                pass
            if process.stdout:
                process.stdout.close()
        if self._stderr is not None:
            self._stderr.close()
            self._stderr = None

    # --- idle shutdown ---
    def _schedule_idle_close(self, seconds: float | None = None) -> None:
        self._cancel_idle_timer()
        self._idle_timer = threading.Timer(seconds or self.IDLE_SECONDS, self._close_if_idle)
        self._idle_timer.daemon = True
        self._idle_timer.start()

    def _cancel_idle_timer(self) -> None:
        if self._idle_timer is not None:
            self._idle_timer.cancel()
            self._idle_timer = None

    def _close_if_idle(self) -> None:
        with self._lock:
            if not self._busy:
                self._terminate()


def _ooxml_to_pdf(source: Path, destination: Path, cancel_event: Event | None) -> None:
    """Render with the bundled viewer (no Office or LibreOffice needed); full quality."""
    converter = _OoxmlConverter()
    try:
        converter.convert(source, destination, cancel_event, "high")
    finally:
        converter.close()


def _ooxml_fast_to_pdf(source: Path, destination: Path, cancel_event: Event | None) -> None:
    """Same renderer with a lower-resolution JPEG bitmap: faster and much smaller."""
    converter = _OoxmlConverter()
    try:
        converter.convert(source, destination, cancel_event, "fast")
    finally:
        converter.close()

def _ooxml_available() -> bool:
    from rgpdf.ooxml_worker import webview_available

    return webview_available()


def builtin_converter_available() -> bool:
    return _ooxml_available()


# Names double as cache keys; bump the suffix whenever the built-in renderer output changes.
OOXML_NAME = "ooxml-r2"
OOXML_FAST_NAME = "ooxml-fast-r2"

# Which converters may be used: "auto" tries Word, then LibreOffice, then the built-in
# renderer; "office" never uses the built-in one; "builtin" uses only the built-in one.
CONVERTER_MODES = ("auto", "office", "builtin", "builtin-fast")
_converter_mode = "auto"
_builtin_pdf_quality = "high"


def set_converter_mode(mode: str, *, quality: str = "high") -> None:
    global _converter_mode, _builtin_pdf_quality
    _converter_mode = mode if mode in CONVERTER_MODES else "auto"
    _builtin_pdf_quality = "fast" if quality == "fast" or mode == "builtin-fast" else "high"


def converter_mode() -> str:
    return _converter_mode


def _converter_names() -> tuple[str, ...]:
    builtin = OOXML_FAST_NAME if _builtin_pdf_quality == "fast" or _converter_mode == "builtin-fast" else OOXML_NAME
    if _converter_mode in ("builtin", "builtin-fast"):
        return (builtin,)
    if _converter_mode == "office":
        return ("microsoft-word", "libreoffice")
    return ("microsoft-word", "libreoffice", builtin)


def available_converters() -> list[Converter]:
    converters: list[Converter] = []
    names = _converter_names()
    if "microsoft-word" in names and sys.platform == "win32":
        try:
            import pythoncom  # noqa: F401
            import win32com.client  # noqa: F401
        except ImportError:
            pass
        else:
            converters.append(("microsoft-word", _word_to_pdf))
    if "libreoffice" in names and _libreoffice_executable() is not None:
        converters.append(("libreoffice", _libreoffice_to_pdf))
    if OOXML_NAME in names and _ooxml_available():
        converters.append((OOXML_NAME, _ooxml_to_pdf))
    if OOXML_FAST_NAME in names and _ooxml_available():
        converters.append((OOXML_FAST_NAME, _ooxml_fast_to_pdf))
    return converters


def _cache_path(source: Path, converter_name: str, cache_root: Path) -> Path:
    stat = source.stat()
    fingerprint = "\0".join(
        (
            CACHE_FORMAT_VERSION,
            converter_name,
            str(source.resolve()),
            str(stat.st_size),
            str(stat.st_mtime_ns),
        )
    )
    digest = hashlib.sha256(fingerprint.encode("utf-8")).hexdigest()
    return cache_root / f"{digest}.pdf"


def cached_word_pdf(source: Path) -> Path | None:
    """Return a valid rendering without starting a converter or requiring one installed."""
    for name in _converter_names():
        destination = _cache_path(source, name, _cache_root())
        if destination.is_file() and destination.stat().st_size:
            stat = destination.stat()
            os.utime(destination, (time.time(), stat.st_mtime))
            return destination
    return None


def _cache_files(root: Path) -> list[tuple[Path, os.stat_result]]:
    if not root.is_dir():
        return []
    files: list[tuple[Path, os.stat_result]] = []
    for path in root.glob("*.pdf"):
        try:
            if path.is_file():
                files.append((path, path.stat()))
        except OSError:
            continue
    return files


def _remove_cache_file(path: Path, size: int) -> CacheCleanupResult:
    try:
        path.unlink()
    except OSError:
        return CacheCleanupResult(failed_files=1)
    return CacheCleanupResult(removed_files=1, removed_bytes=size)


def _combine_cleanup_results(
    first: CacheCleanupResult, second: CacheCleanupResult
) -> CacheCleanupResult:
    return CacheCleanupResult(
        removed_files=first.removed_files + second.removed_files,
        removed_bytes=first.removed_bytes + second.removed_bytes,
        failed_files=first.failed_files + second.failed_files,
    )


def cleanup_word_cache(
    *,
    cache_root: Path | None = None,
    max_age_days: int = CACHE_MAX_AGE_DAYS,
    max_bytes: int = CACHE_MAX_BYTES,
    now: float | None = None,
) -> CacheCleanupResult:
    """Remove stale entries, then evict least-recently-used entries to the size cap."""
    root = cache_root or _cache_root()
    current_time = time.time() if now is None else now
    cutoff = current_time - max_age_days * 24 * 60 * 60
    result = CacheCleanupResult()
    remaining: list[tuple[Path, os.stat_result]] = []

    for path, stat in _cache_files(root):
        last_used = max(stat.st_atime, stat.st_mtime)
        if last_used < cutoff:
            result = _combine_cleanup_results(
                result, _remove_cache_file(path, stat.st_size)
            )
            if path.exists():
                remaining.append((path, stat))
        else:
            remaining.append((path, stat))

    total_bytes = sum(stat.st_size for _path, stat in remaining)
    for path, stat in sorted(remaining, key=lambda item: item[1].st_atime):
        if total_bytes <= max_bytes:
            break
        removed = _remove_cache_file(path, stat.st_size)
        result = _combine_cleanup_results(result, removed)
        if removed.removed_files:
            total_bytes -= stat.st_size
    return result


def clear_word_cache(*, cache_root: Path | None = None) -> CacheCleanupResult:
    """Remove all cached Word renderings that are not locked by another process."""
    root = cache_root or _cache_root()
    result = CacheCleanupResult()
    for path, stat in _cache_files(root):
        result = _combine_cleanup_results(
            result, _remove_cache_file(path, stat.st_size)
        )
    return result


def convert_word_to_pdf(
    source: Path,
    *,
    cancel_event: Event | None = None,
    cache_root: Path | None = None,
    converters: list[Converter] | None = None,
    conversion_started: Callable[[], None] | None = None,
    progress: Callable[[int, int], None] | None = None,
) -> Path:
    """Convert *source* to a cached PDF using Word, then LibreOffice, then the built-in renderer."""
    candidates = available_converters() if converters is None else converters
    if not candidates:
        raise WordConversionError(
            "No Word converter is available. Install Microsoft Word or LibreOffice, "
            "or enable the built-in converter."
        )

    root = cache_root or _cache_root()
    root.mkdir(parents=True, exist_ok=True)
    cached_paths = [(_cache_path(source, name, root), name) for name, _ in candidates]
    for destination, _name in cached_paths:
        if destination.is_file() and destination.stat().st_size:
            stat = destination.stat()
            os.utime(destination, (time.time(), stat.st_mtime))
            return destination

    failures: list[str] = []
    for name, convert in candidates:
        if cancel_event and cancel_event.is_set():
            raise ConversionCancelled("Word conversion was cancelled.")
        destination = _cache_path(source, name, root)
        temporary = destination.with_suffix(".tmp.pdf")
        temporary.unlink(missing_ok=True)
        try:
            if conversion_started:
                conversion_started()
            _progress_local.callback = progress
            try:
                convert(source, temporary, cancel_event)
            finally:
                _progress_local.callback = None
            if not temporary.is_file() or not temporary.stat().st_size:
                raise WordConversionError(f"{name} produced an empty PDF file.")
            temporary.replace(destination)
            return destination
        except ConversionCancelled:
            temporary.unlink(missing_ok=True)
            raise
        except Exception as exc:
            temporary.unlink(missing_ok=True)
            failures.append(f"{name}: {str(exc) or type(exc).__name__}")

    raise WordConversionError("; ".join(failures))
