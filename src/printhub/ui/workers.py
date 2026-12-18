"""Background workers so printing/scanning never freeze the window."""

from __future__ import annotations

from PyQt6.QtCore import QObject, pyqtSignal

from ..core import cups, scanner


class PrintWorker(QObject):
    finished = pyqtSignal(str)
    failed = pyqtSignal(str)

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

    def run(self):
        tmp = None
        try:
            expanded, tmp = cups.build_print_files(
                self._files, self._render, self._reverse)
            if not expanded:
                raise RuntimeError("Nothing to print (PDF rendering produced no pages).")
            result = cups.print_files(
                expanded, self._destination, copies=self._copies,
                color=self._color, media=self._media, fit_to_page=self._fit)
            self.finished.emit(result)
        except Exception as e:  # surfaced verbatim in the UI
            self.failed.emit(str(e))
        finally:
            if tmp is not None:
                tmp.cleanup()


class ScanWorker(QObject):
    finished = pyqtSignal(str)
    failed = pyqtSignal(str)

    def __init__(self, device, mode_label, resolution, out_png):
        super().__init__()
        self._device = device
        self._mode = mode_label
        self._resolution = resolution
        self._out = out_png

    def run(self):
        try:
            path = scanner.scan(self._device, self._mode,
                                self._resolution, self._out)
            self.finished.emit(str(path))
        except Exception as e:
            self.failed.emit(str(e))
