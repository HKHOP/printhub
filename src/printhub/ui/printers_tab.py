"""Printers tab: list queues, set default, add/remove network printers."""

from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import (
    QHBoxLayout, QInputDialog, QListWidget, QListWidgetItem, QMessageBox,
    QPushButton, QVBoxLayout, QWidget,
)

from ..core import cups
from .refresh import RefreshRunner


class PrintersTab(QWidget):
    def __init__(self, status):
        super().__init__()
        self._status = status  # callable(str) -> status bar message

        layout = QVBoxLayout(self)
        self.list = QListWidget()
        self.list.itemDoubleClicked.connect(lambda _: self.set_default())
        layout.addWidget(self.list)

        row = QHBoxLayout()
        self.btn_refresh = QPushButton(QIcon.fromTheme("view-refresh"), "Refresh")
        self.btn_default = QPushButton(QIcon.fromTheme("dialog-ok-apply"), "Set as Default")
        self.btn_add = QPushButton(QIcon.fromTheme("list-add"), "Add Network Printer…")
        self.btn_remove = QPushButton(QIcon.fromTheme("list-remove"), "Remove")
        for b in (self.btn_refresh, self.btn_default, self.btn_add, self.btn_remove):
            row.addWidget(b)
        layout.addLayout(row)

        self.btn_refresh.clicked.connect(self.refresh)
        self.btn_default.clicked.connect(self.set_default)
        self.btn_add.clicked.connect(self.add_printer)
        self.btn_remove.clicked.connect(self.remove_printer)
        self.refresh()

    # -- helpers ---------------------------------------------------------
    def _selected(self) -> str | None:
        item = self.list.currentItem()
        return item.data(Qt.ItemDataRole.UserRole) if item else None

    def refresh(self):
        # Background query — lpstat/discovery can take seconds on a
        # sleeping/offline printer; never block the UI thread.
        if not hasattr(self, "_runner"):
            self._runner = RefreshRunner(self)
        self._runner.run(
            "printers", on_finished=self._apply_printers,
            on_failed=lambda m: self._status(f"Could not list printers: {m}"))

    def _apply_printers(self, printers):
        selected = self._selected()
        self.list.clear()
        for p in printers:
            bits = []
            if p.is_default:
                bits.append("default")
            if p.state:
                bits.append(p.state)
            if not p.accepting:
                bits.append("not accepting jobs")
            text = p.name + (f"  —  {', '.join(bits)}" if bits else "")
            item = QListWidgetItem(QIcon.fromTheme("printer"), text)
            item.setData(Qt.ItemDataRole.UserRole, p.name)
            if p.is_default:
                font = item.font()
                font.setBold(True)
                item.setFont(font)
            self.list.addItem(item)
            if p.name == selected:
                self.list.setCurrentItem(item)
        if not printers:
            self.list.addItem(QListWidgetItem(
                QIcon.fromTheme("dialog-error"), "No printers found — use “Add Network Printer…”"))
        self._status(f"{len(printers)} printer(s) configured.")

    def set_default(self):
        name = self._selected()
        if not name:
            return
        self._runner.run("set-default", on_finished=lambda _: self._defaulted(name),
                         on_failed=lambda m: QMessageBox.critical(self, "Could not set default", m),
                         action=lambda: cups.set_default_printer(name))
        self._status(f"Setting {name} as default…")

    def _defaulted(self, name):
        self._status(f"{name} is now the default printer.")
        self.refresh()

    def add_printer(self):
        self._runner.run("discover", on_finished=self._choose_discovered,
                         on_failed=lambda m: QMessageBox.critical(self, "Discovery failed", m))
        self._status("Searching for network printers…")

    def _choose_discovered(self, found):
        if not found:
            QMessageBox.information(
                self, "No printers found",
                "No network printers were discovered.\n"
                "Make sure the printer is on and on the same Wi-Fi/network.")
            return
        labels = [f"{p.name}  ({p.uri})" for p in found]
        choice, ok = QInputDialog.getItem(
            self, "Add Network Printer", "Select a printer:", labels, 0, False)
        if not ok or not choice:
            return
        printer = found[labels.index(choice)]
        self._runner.run("add-printer", on_finished=lambda queue: self._added(queue, printer),
                         on_failed=lambda m: QMessageBox.critical(self, "Could not add printer", m),
                         action=lambda: cups.add_discovered(printer))
        self._status(f"Adding {printer.name}…")

    def _added(self, queue, printer):
        self._status(f"Added printer {queue} ({printer.uri}).")
        self.refresh()

    def remove_printer(self):
        name = self._selected()
        if not name:
            return
        answer = QMessageBox.question(
            self, "Remove printer", f"Remove printer “{name}”?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if answer != QMessageBox.StandardButton.Yes:
            return
        self._runner.run("remove-printer", on_finished=lambda _: self._removed(name),
                         on_failed=lambda m: QMessageBox.critical(self, "Could not remove printer", m),
                         action=lambda: cups.remove_printer(name))
        self._status(f"Removing {name}…")

    def _removed(self, name):
        self._status(f"Removed printer {name}.")
        self.refresh()
