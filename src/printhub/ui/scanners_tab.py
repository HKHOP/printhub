"""Scanners tab: discover and manage app-saved SANE devices/default."""

from __future__ import annotations

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import (
    QHBoxLayout, QInputDialog, QListWidget, QListWidgetItem, QMessageBox,
    QPushButton, QVBoxLayout, QWidget,
)

from ..core import scanner
from .refresh import RefreshRunner
from .scanner_preferences import (
    default_scanner, managed_scanners, save_default_scanner,
    save_managed_scanners,
)


class ScannersTab(QWidget):
    scanners_updated = pyqtSignal(object, str)

    def __init__(self, status):
        super().__init__()
        self._status = status
        self._available: list[scanner.Scanner] = []
        self._runner = RefreshRunner(self)

        layout = QVBoxLayout(self)
        self.list = QListWidget()
        self.list.itemDoubleClicked.connect(lambda _: self.set_default())
        layout.addWidget(self.list)

        row = QHBoxLayout()
        self.btn_refresh = QPushButton(QIcon.fromTheme("view-refresh"), "Refresh")
        self.btn_default = QPushButton(QIcon.fromTheme("dialog-ok-apply"), "Set as Default")
        self.btn_add = QPushButton(QIcon.fromTheme("list-add"), "Add Discovered…")
        self.btn_manual = QPushButton("Add Manually…")
        self.btn_remove = QPushButton(QIcon.fromTheme("list-remove"), "Remove")
        for button in (self.btn_refresh, self.btn_default, self.btn_add,
                       self.btn_manual, self.btn_remove):
            row.addWidget(button)
        layout.addLayout(row)

        self.btn_refresh.clicked.connect(self.refresh)
        self.btn_default.clicked.connect(self.set_default)
        self.btn_add.clicked.connect(self.add_discovered)
        self.btn_manual.clicked.connect(self.add_manual)
        self.btn_remove.clicked.connect(self.remove_scanner)
        self.refresh()

    def _selected_device(self) -> str | None:
        item = self.list.currentItem()
        return item.data(Qt.ItemDataRole.UserRole) if item else None

    def refresh(self):
        self._runner.run(
            "scanners", on_finished=self._apply_devices,
            on_failed=lambda message: self._status(f"Could not discover scanners: {message}"))
        self._status("Searching for scanners…")

    def _apply_devices(self, devices: list[scanner.Scanner]):
        self._available = devices
        selected = self._selected_device()
        managed = managed_scanners()
        default = default_scanner()
        available_by_id = {item.device: item for item in devices}
        ids = list(dict.fromkeys([item.device for item in devices] + list(managed)))

        self.list.clear()
        for device in ids:
            is_managed = device in managed
            detected = available_by_id.get(device)
            label = managed.get(device) or (detected.label if detected else device)
            flags = []
            if device == default:
                flags.append("default")
            flags.append("added" if is_managed else "available")
            item = QListWidgetItem(
                QIcon.fromTheme("scanner"), f"{label}  —  {', '.join(flags)}")
            item.setData(Qt.ItemDataRole.UserRole, device)
            if device == default:
                font = item.font()
                font.setBold(True)
                item.setFont(font)
            self.list.addItem(item)
            if device == selected:
                self.list.setCurrentItem(item)

        if not ids:
            self.list.addItem(QListWidgetItem(
                QIcon.fromTheme("dialog-information"),
                "No scanners found. Add a SANE device identifier manually."))

        if default not in managed and managed:
            default = next(iter(managed))
            save_default_scanner(default)
        elif not managed and default:
            default = ""
            save_default_scanner(default)
        self._emit_managed(managed, default)
        self._status(f"{len(devices)} scanner(s) discovered; {len(managed)} added.")

    def _emit_managed(self, managed: dict[str, str], default: str):
        self.scanners_updated.emit(
            [scanner.Scanner(device=device, label=label)
             for device, label in managed.items()], default)

    def publish_current(self):
        managed = managed_scanners()
        self._emit_managed(managed, default_scanner())

    def add_discovered(self):
        managed = managed_scanners()
        choices = [item for item in self._available if item.device not in managed]
        if not choices:
            QMessageBox.information(
                self, "No new scanners",
                "Refresh to search again, or add a SANE device identifier manually.")
            return
        labels = [f"{item.label}  ({item.device})" for item in choices]
        choice, accepted = QInputDialog.getItem(
            self, "Add Discovered Scanner", "Select a scanner:", labels, 0, False)
        if not accepted or not choice:
            return
        selected = choices[labels.index(choice)]
        managed[selected.device] = selected.label
        save_managed_scanners(managed)
        if not default_scanner():
            save_default_scanner(selected.device)
        self._apply_devices(self._available)
        self._status(f"Added scanner {selected.label}.")

    def add_manual(self):
        label, accepted = QInputDialog.getText(
            self, "Add Scanner Manually", "Scanner name:")
        if not accepted or not label.strip():
            return
        device, accepted = QInputDialog.getText(
            self, "Add Scanner Manually", "SANE device identifier:")
        if not accepted or not device.strip():
            return
        self._status(f"Checking scanner {label.strip()}…")
        self._runner.run(
            "validate-manual-scanner",
            on_finished=self._manual_added,
            on_failed=lambda message: QMessageBox.critical(
                self, "Could not add scanner", message),
            action=lambda: scanner.validate_device(device.strip(), label.strip()))

    def _manual_added(self, device: scanner.Scanner):
        managed = managed_scanners()
        managed[device.device] = device.label
        save_managed_scanners(managed)
        if not default_scanner():
            save_default_scanner(device.device)
        self._apply_devices(self._available)
        self._status(f"Added scanner {device.label}.")

    def set_default(self):
        device = self._selected_device()
        managed = managed_scanners()
        if not device or device not in managed:
            return
        save_default_scanner(device)
        self._apply_devices(self._available)
        self._status(f"{managed[device]} is now the default scanner.")

    def remove_scanner(self):
        device = self._selected_device()
        managed = managed_scanners()
        if not device or device not in managed:
            QMessageBox.information(
                self, "Scanner not added", "Select an added scanner to remove it.")
            return
        label = managed[device]
        answer = QMessageBox.question(
            self, "Remove scanner", f"Remove scanner “{label}” from PrintHub?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if answer != QMessageBox.StandardButton.Yes:
            return
        del managed[device]
        save_managed_scanners(managed)
        default = default_scanner()
        if default == device:
            default = next(iter(managed), "")
            save_default_scanner(default)
        self._apply_devices(self._available)
        self._status(f"Removed scanner {label} from PrintHub.")
