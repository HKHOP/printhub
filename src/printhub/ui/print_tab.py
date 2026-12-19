"""Print tab: files in, printed pages out — with the blank-PDF fix built in."""

from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import QThread, Qt
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import (
    QCheckBox, QComboBox, QFileDialog, QFormLayout, QHBoxLayout, QListWidget,
    QMessageBox, QPushButton, QSpinBox, QVBoxLayout, QWidget, QProgressBar,
)

from ..core import cups
from .workers import PrintWorker
from .refresh import RefreshRunner

FILE_FILTER = (
    "Printable files (*.pdf *.png *.jpg *.jpeg *.bmp *.gif *.tif *.tiff "
    "*.txt *.ps *.eps);;PDF files (*.pdf);;Images (*.png *.jpg *.jpeg "
    "*.bmp *.gif *.tif *.tiff);;Text files (*.txt);;All files (*)"
)

MEDIA_CHOICES = [
    ("A4", "A4"),
    ("A4 (borderless)", "A4.Borderless"),
    ("Letter", "Letter"),
    ("Legal", "Legal"),
    ("A5", "A5"),
    ("Photo 4×6 (borderless)", "4x6.Borderless"),
]


class PrintTab(QWidget):
    def __init__(self, status):
        super().__init__()
        self._status = status
        self._thread: QThread | None = None
        self._worker: PrintWorker | None = None

        layout = QVBoxLayout(self)
        layout.addWidget(self._files_box())
        layout.addWidget(self._options_box())
        self.btn_print = QPushButton(QIcon.fromTheme("document-print"), "Print")
        self.btn_print.setMinimumHeight(40)
        self.btn_print.clicked.connect(self.start_printing)
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.hide()
        self.btn_cancel = QPushButton("Cancel")
        self.btn_cancel.hide()
        self.btn_cancel.clicked.connect(self.cancel_printing)
        action_row = QHBoxLayout()
        action_row.addWidget(self.btn_print)
        action_row.addWidget(self.btn_cancel)
        layout.addLayout(action_row)
        layout.addWidget(self.progress)

    # -- files ------------------------------------------------------------
    def _files_box(self) -> QWidget:
        box = QWidget()
        lay = QVBoxLayout(box)
        self.file_list = QListWidget()
        self.file_list.setAcceptDrops(True)
        self.file_list.setDragDropMode(QListWidget.DragDropMode.InternalMove)
        lay.addWidget(self.file_list)
        row = QHBoxLayout()
        b_add = QPushButton(QIcon.fromTheme("document-open"), "Add Files…")
        b_remove = QPushButton(QIcon.fromTheme("list-remove"), "Remove Selected")
        b_clear = QPushButton("Clear")
        b_add.clicked.connect(self.add_files)
        b_remove.clicked.connect(
            lambda: [self.file_list.takeItem(r) for r in
                     sorted((i.row() for i in self.file_list.selectedItems()), reverse=True)])
        b_clear.clicked.connect(self.file_list.clear)
        for b in (b_add, b_remove, b_clear):
            row.addWidget(b)
        lay.addLayout(row)
        return box

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event):
        for url in event.mimeData().urls():
            if url.isLocalFile():
                self.file_list.addItem(url.toLocalFile())
        event.acceptProposedAction()

    def add_files(self):
        paths, _ = QFileDialog.getOpenFileNames(self, "Select files to print", "", FILE_FILTER)
        for p in paths:
            self.file_list.addItem(p)

    # -- options ----------------------------------------------------------
    def _options_box(self) -> QWidget:
        box = QWidget()
        form = QFormLayout(box)

        self._runner = RefreshRunner(self)
        self.dest_combo = QComboBox()
        self.refresh_printers()
        form.addRow("Printer:", self.dest_combo)

        self.copies_spin = QSpinBox()
        self.copies_spin.setRange(1, 99)
        form.addRow("Copies:", self.copies_spin)

        self.color_combo = QComboBox()
        self.color_combo.addItems(["Color", "Black & white"])
        form.addRow("Color:", self.color_combo)

        self.media_combo = QComboBox()
        for label, value in MEDIA_CHOICES:
            self.media_combo.addItem(label, value)
        form.addRow("Paper size:", self.media_combo)

        self.fit_check = QCheckBox("Fit to page")
        self.fit_check.setChecked(True)
        form.addRow("", self.fit_check)

        self.render_check = QCheckBox("Print PDFs as rendered images (fixes blank-page PDFs)")
        self.render_check.setChecked(False)
        self.render_check.setToolTip(
            "Enable this fallback for PDFs that print blank through CUPS. It uses "
            "more time and temporary disk space than direct printing.")
        form.addRow("", self.render_check)

        self.reverse_check = QCheckBox("Reverse order (face-up tray: first page ends on top)")
        self.reverse_check.setChecked(True)
        form.addRow("", self.reverse_check)

        return box

    def refresh_printers(self):
        if not hasattr(self, "_runner"):
            self._runner = RefreshRunner(self)
        self._runner.run("printers", on_finished=self._apply_destinations,
                         on_failed=lambda m: self._status(f"Could not list printers: {m}"))

    def _apply_destinations(self, printers):
        current = self.dest_combo.currentText()
        self.dest_combo.clear()
        names = [p.name for p in printers]
        default = next((p.name for p in printers if p.is_default), "")
        self.dest_combo.addItems(names)
        if current in names:
            self.dest_combo.setCurrentText(current)
        elif default in names:
            self.dest_combo.setCurrentText(default)

    # -- printing ---------------------------------------------------------
    def start_printing(self):
        files = [self.file_list.item(i).text() for i in range(self.file_list.count())]
        dest = self.dest_combo.currentText()
        if not files:
            QMessageBox.information(self, "Nothing to print", "Add at least one file first.")
            return
        if not dest:
            QMessageBox.information(self, "No printer", "No printer selected. Add one in the Printers tab.")
            return
        missing = [p for p in files if not Path(p).is_file()]
        if missing:
            QMessageBox.warning(self, "File not found", "These files are unavailable:\n" + "\n".join(missing[:8]))
            return
        media = self.media_combo.currentData()
        self.btn_print.setEnabled(False)
        self.btn_print.setText("Printing…")
        self.progress.setValue(0)
        self.progress.show()
        self.btn_cancel.show()
        self._worker = PrintWorker(
            files=files, destination=dest,
            copies=self.copies_spin.value(),
            color=self.color_combo.currentText() == "Color",
            media=media, fit_to_page=self.fit_check.isChecked(),
            render_pdfs=self.render_check.isChecked(),
            reverse_order=self.reverse_check.isChecked())
        self._thread = QThread()
        self._worker.moveToThread(self._thread)
        self._thread.started.connect(self._worker.run)
        self._worker.finished.connect(self._on_done)
        self._worker.failed.connect(self._on_failed)
        self._worker.cancelled.connect(self._on_cancelled)
        self._worker.progress.connect(self._on_progress)
        self._worker.finished.connect(self._thread.quit)
        self._worker.failed.connect(self._thread.quit)
        self._worker.cancelled.connect(self._thread.quit)
        self._thread.start()
        self._status(f"Sending {len(files)} file(s) to {dest}…")

    def _reset_button(self):
        self.btn_print.setEnabled(True)
        self.btn_print.setText("Print")
        self.btn_cancel.hide()
        self.btn_cancel.setEnabled(True)
        self.progress.hide()

    def _on_progress(self, value: int, message: str):
        self.progress.setValue(value)
        self._status(message)

    def cancel_printing(self):
        if self._worker:
            self.btn_cancel.setEnabled(False)
            self._status("Cancelling print operation…")
            self._worker.cancel()

    def _on_cancelled(self):
        self._reset_button()
        self.btn_cancel.setEnabled(True)
        self._status("Print operation cancelled.")

    def _on_done(self, result: str):
        self._reset_button()
        self._status(f"Printed: {result}")
        QMessageBox.information(self, "PrintHub", f"Sent to printer.\n{result}")

    def _on_failed(self, error: str):
        self._reset_button()
        self.btn_cancel.setEnabled(True)
        self._status("Printing failed.")
        QMessageBox.critical(self, "Print failed", error)
