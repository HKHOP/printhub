"""Scan tab: SANE devices, scan to PNG/PDF with live preview."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from PyQt6.QtCore import QThread, Qt, pyqtSignal
from PyQt6.QtGui import QIcon, QImageReader, QPixmap
from PyQt6.QtWidgets import (
    QFileDialog, QFormLayout, QHBoxLayout, QLabel, QMessageBox, QPushButton,
    QScrollArea, QVBoxLayout, QWidget, QApplication, QComboBox, QProgressBar,
)

from ..core import scanner
from .workers import ScanWorker


class ScanTab(QWidget):
    refresh_requested = pyqtSignal()

    def __init__(self, status):
        super().__init__()
        self._status = status
        self._thread: QThread | None = None
        self._worker: ScanWorker | None = None
        self._last_scan: Path | None = None

        layout = QVBoxLayout(self)

        form = QFormLayout()
        self.device_combo = QComboBox()
        form.addRow("Scanner:", self.device_combo)
        self.mode_combo = QComboBox()
        self.mode_combo.addItems(list(scanner.SCAN_MODES.keys()))
        form.addRow("Mode:", self.mode_combo)
        self.res_combo = QComboBox()
        for r in scanner.SCAN_RESOLUTIONS:
            self.res_combo.addItem(f"{r} dpi", r)
        self.res_combo.setCurrentText("300 dpi")
        form.addRow("Resolution:", self.res_combo)
        layout.addLayout(form)

        self.hint_label = QLabel(
            "No scanners found. Make sure the printer/scanner is switched on "
            "and on the same Wi-Fi/network, then press Refresh.")
        self.hint_label.setWordWrap(True)
        layout.addWidget(self.hint_label)

        self.preview = QLabel("Scan preview will appear here")
        self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview.setMinimumHeight(260)
        scroll = QScrollArea()
        scroll.setWidget(self.preview)
        scroll.setWidgetResizable(True)
        layout.addWidget(scroll)

        row = QHBoxLayout()
        self.btn_refresh = QPushButton(QIcon.fromTheme("view-refresh"), "Refresh Scanners")
        self.btn_scan = QPushButton(QIcon.fromTheme("scanner"), "Scan")
        self.btn_png = QPushButton("Save PNG…")
        self.btn_pdf = QPushButton("Save PDF…")
        self.btn_cancel = QPushButton("Cancel")
        self.progress = QProgressBar()
        self.progress.setRange(0, 0)
        self.progress.hide()
        self.btn_cancel.hide()
        self.btn_scan.setMinimumHeight(36)
        for b in (self.btn_refresh, self.btn_scan, self.btn_png, self.btn_pdf, self.btn_cancel):
            row.addWidget(b)
        layout.addLayout(row)
        layout.addWidget(self.progress)

        self.btn_refresh.clicked.connect(self.refresh_devices)
        self.btn_scan.clicked.connect(self.start_scan)
        self.btn_cancel.clicked.connect(self.cancel_scan)
        self.btn_png.clicked.connect(self.save_as_png)
        self.btn_pdf.clicked.connect(self.save_as_pdf)
        self._set_scan_controls(False)

    def _set_scan_controls(self, enabled: bool):
        self.btn_scan.setEnabled(enabled)
        has_scan = bool(self._last_scan and self._last_scan.exists())
        self.btn_png.setEnabled(has_scan)
        self.btn_pdf.setEnabled(has_scan)

    def refresh_devices(self):
        self.refresh_requested.emit()

    def set_scanners(self, devices, default_device: str = ""):
        current = self.device_combo.currentData()
        self.device_combo.clear()
        for s in devices:
            self.device_combo.addItem(s.label, s.device)
        found = len(devices) > 0
        self.hint_label.setVisible(not found)
        self.hint_label.setText(
            "No scanners added. Open the Scanners tab to discover or add a device."
        )
        if current and self.device_combo.findData(current) >= 0:
            self.device_combo.setCurrentIndex(self.device_combo.findData(current))
        elif default_device and self.device_combo.findData(default_device) >= 0:
            self.device_combo.setCurrentIndex(self.device_combo.findData(default_device))
        self._set_scan_controls(found)
        if found:
            self._status(f"{len(devices)} scanner(s) found.")
        else:
            self._status("No scanners added. Add one in the Scanners tab.")

    def start_scan(self):
        device = self.device_combo.currentData()
        if not device:
            QMessageBox.information(self, "No scanner", "Select a scanner first (or press Refresh).")
            return
        scans_dir = Path.home() / "Pictures" / "Scans"
        dest, _ = QFileDialog.getSaveFileName(
            self, "Save scanned page", str(scans_dir / datetime.now().strftime("scan-%Y%m%d-%H%M%S.png")),
            "PNG image (*.png)")
        if not dest:
            return
        out = Path(dest)
        self.btn_scan.setEnabled(False)
        self.btn_scan.setText("Scanning…")
        self.btn_cancel.show()
        self.btn_cancel.setEnabled(True)
        self.progress.show()
        self._worker = ScanWorker(device, self.mode_combo.currentText(),
                                  int(self.res_combo.currentData()), str(out))
        self._thread = QThread()
        self._worker.moveToThread(self._thread)
        self._thread.started.connect(self._worker.run)
        self._worker.finished.connect(self._on_done)
        self._worker.failed.connect(self._on_failed)
        self._worker.cancelled.connect(self._on_cancelled)
        self._worker.progress.connect(self._status)
        self._worker.finished.connect(self._thread.quit)
        self._worker.failed.connect(self._thread.quit)
        self._worker.cancelled.connect(self._thread.quit)
        self._thread.start()
        self._status("Scanning…")

    def _on_done(self, path: str):
        self._reset_scan()
        self._last_scan = Path(path)
        reader = QImageReader(path)
        reader.setScaledSize(reader.size().scaled(
            640, 640, Qt.AspectRatioMode.KeepAspectRatio))
        pix = QPixmap.fromImageReader(reader)
        if not pix.isNull():
            self.preview.setPixmap(pix.scaled(
                640, 640, Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation))
        self.btn_png.setEnabled(True)
        self.btn_pdf.setEnabled(True)
        self._status(f"Scanned → {path}")

    def _on_failed(self, error: str):
        self._reset_scan()
        self._status("Scanning failed.")
        QMessageBox.critical(self, "Scan failed", error)

    def cancel_scan(self):
        if self._worker:
            self.btn_cancel.setEnabled(False)
            self._status("Cancelling scan…")
            self._worker.cancel()

    def _on_cancelled(self):
        self._reset_scan()
        self._status("Scan cancelled.")

    def _reset_scan(self):
        self.btn_scan.setEnabled(True)
        self.btn_scan.setText("Scan")
        self.btn_cancel.hide()
        self.btn_cancel.setEnabled(True)
        self.progress.hide()

    def save_as_png(self):
        if not self._last_scan or not self._last_scan.exists():
            return
        dest, _ = QFileDialog.getSaveFileName(
            self, "Save scan as PNG", str(self._last_scan), "PNG image (*.png)")
        if dest:
            scanner.copy_scan(self._last_scan, dest)
            self._status(f"Saved → {dest}")

    def save_as_pdf(self):
        if not self._last_scan or not self._last_scan.exists():
            return
        default = str(self._last_scan.with_suffix(".pdf"))
        dest, _ = QFileDialog.getSaveFileName(
            self, "Save scan as PDF", default, "PDF document (*.pdf)")
        if not dest:
            return
        try:
            scanner.png_to_pdf(self._last_scan, dest)
            self._status(f"Saved → {dest}")
        except Exception as e:
            QMessageBox.critical(self, "Could not save PDF", str(e))
