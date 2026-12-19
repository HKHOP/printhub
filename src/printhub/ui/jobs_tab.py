"""Jobs tab: live CUPS queue with cancel."""

from __future__ import annotations

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import (
    QHBoxLayout, QListWidget, QListWidgetItem, QMessageBox, QPushButton,
    QVBoxLayout, QWidget,
)

from ..core import cups
from .refresh import RefreshRunner


class JobsTab(QWidget):
    def __init__(self, status):
        super().__init__()
        self._status = status
        layout = QVBoxLayout(self)
        self.list = QListWidget()
        layout.addWidget(self.list)
        row = QHBoxLayout()
        self.btn_refresh = QPushButton(QIcon.fromTheme("view-refresh"), "Refresh")
        self.btn_cancel = QPushButton(QIcon.fromTheme("process-stop"), "Cancel Job")
        self.btn_refresh.clicked.connect(self.refresh)
        self.btn_cancel.clicked.connect(self.cancel_selected)
        row.addWidget(self.btn_refresh)
        row.addWidget(self.btn_cancel)
        layout.addLayout(row)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self.refresh)
        self._timer.setInterval(5000)
        self.refresh()

    def refresh(self):
        if not hasattr(self, "_runner"):
            self._runner = RefreshRunner(self)
        self._runner.run(
            "jobs", on_finished=self._apply_jobs,
            on_failed=lambda m: self._status(f"Could not read job queue: {m}"))

    def set_active(self, active: bool):
        if active:
            self._timer.start()
            self.refresh()
        else:
            self._timer.stop()

    def _apply_jobs(self, jobs):
        current = self.list.currentItem()
        current_id = current.data(Qt.ItemDataRole.UserRole) if current else None
        self.list.clear()
        for job in jobs:
            size_kb = f"{job.size // 1024} KB" if job.size else ""
            text = "  —  ".join(x for x in (job.job_id, job.user, size_kb, job.submitted) if x)
            item = QListWidgetItem(QIcon.fromTheme("document-print"), text)
            item.setData(Qt.ItemDataRole.UserRole, job.job_id)
            self.list.addItem(item)
            if job.job_id == current_id:
                self.list.setCurrentItem(item)
        if not jobs:
            self.list.addItem(QListWidgetItem("No jobs in queue."))

    def cancel_selected(self):
        item = self.list.currentItem()
        if not item:
            return
        job_id = item.data(Qt.ItemDataRole.UserRole)
        if not job_id:
            return
        try:
            cups.cancel_job(job_id)
            self._status(f"Cancelled job {job_id}.")
            self.refresh()
        except Exception as e:
            QMessageBox.critical(self, "Could not cancel job", str(e))
