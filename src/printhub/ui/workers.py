"""Background workers so printing/scanning/refreshing never freeze the window.

Refresh jobs run on the global QThreadPool via QRunnable: lpstat/lpinfo/
scanimage can each take seconds (network discovery, sleeping printers),
so they must never run synchronously in a UI slot.
"""

from __future__ import annotations

import threading

from PyQt6.QtCore import QObject, QRunnable, pyqtSignal

from ..core import cups, scanner


class _Signals(QObject):
    finished = pyqtSignal(str, object)   # (kind, payload)
    failed = pyqtSignal(str, str)        # (kind, error message)


class RefreshRunnable(QRunnable):
    """One CUPS/SANE query on a pool thread; results via signals (UI thread)."""

    def __init__(self, kind: str, signals: _Signals, action=None):
        super().__init__()
        self.kind = kind
        self.signals = signals
        self.action = action

    def run(self):
        # The owning tab may be destroyed while a query is in flight
        # (app closing) — emitting to a deleted QObject would crash.
        try:
            if self.kind == "printers":
                payload = cups.list_printers()
            elif self.kind == "jobs":
                payload = cups.list_jobs()
            elif self.kind == "scanners":
                payload = scanner.list_scanners()
            elif self.kind == "discover":
                payload = cups.discover_printers()
            elif self.action is not None:
                payload = self.action()
            else:
                payload = None
            try:
                self.signals.finished.emit(self.kind, payload)
            except RuntimeError:
                pass
        except Exception as e:
            try:
                self.signals.failed.emit(self.kind, str(e))
            except RuntimeError:
                pass


class PrintWorker(QObject):
    finished = pyqtSignal(str)
    failed = pyqtSignal(str)
    cancelled = pyqtSignal()
    progress = pyqtSignal(int, str)

    def __init__(self, files, destination, copies, color, media,
                 fit_to_page, render_pdfs, reverse_order):
        super().__init__()
        self._files = files
        self._destination = destination
        self._copies = copies
        self._color = color
        self._media = media
        self._fit = fit_to_page
        self._render = render_pdfs
        self._reverse = reverse_order
        self._cancel_event = threading.Event()

    def cancel(self):
        self._cancel_event.set()

    def run(self):
        tmp = None
        try:
            expanded, tmp = cups.build_print_files(
                self._files, self._render, self._reverse,
                cancel_event=self._cancel_event,
                progress=lambda value: self.progress.emit(value, "Preparing files…"))
            if not expanded:
                raise RuntimeError("Nothing to print (PDF rendering produced no pages).")
            result = cups.print_files(
                expanded, self._destination, copies=self._copies,
                color=self._color, media=self._media, fit_to_page=self._fit,
                cancel_event=self._cancel_event,
                progress=lambda value: self.progress.emit(value, "Submitting print job…"))
            self.finished.emit(result)
        except cups.OperationCancelled:
            self.cancelled.emit()
        except Exception as e:  # surfaced verbatim in the UI
            self.failed.emit(str(e))
        finally:
            if tmp is not None:
                tmp.cleanup()


class ScanWorker(QObject):
    finished = pyqtSignal(str)
    failed = pyqtSignal(str)
    cancelled = pyqtSignal()
    progress = pyqtSignal(str)

    def __init__(self, device, mode_label, resolution, out_png):
        super().__init__()
        self._device = device
        self._mode = mode_label
        self._resolution = resolution
        self._out = out_png
        self._cancel_event = threading.Event()

    def cancel(self):
        self._cancel_event.set()

    def run(self):
        try:
            path = scanner.scan(self._device, self._mode,
                                self._resolution, self._out,
                                cancel_event=self._cancel_event,
                                progress=self.progress.emit)
            self.finished.emit(str(path))
        except RuntimeError as e:
            if self._cancel_event.is_set():
                self.cancelled.emit()
            else:
                self.failed.emit(str(e))
        except Exception as e:
            self.failed.emit(str(e))
