"""Main window: one window, four tabs — Printers / Print / Jobs / Scan."""

from __future__ import annotations

from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QMainWindow, QTabWidget

from .jobs_tab import JobsTab
from .print_tab import PrintTab
from .printers_tab import PrintersTab
from .scan_tab import ScanTab


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("PrintHub")
        self.setWindowIcon(QIcon.fromTheme("printhub", QIcon.fromTheme("printer")))
        self.resize(920, 640)

        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        self.printers_tab = PrintersTab(self._set_status)
        self.print_tab = PrintTab(self._set_status)
        self.jobs_tab = JobsTab(self._set_status)
        self.scan_tab = ScanTab(self._set_status)

        self.tabs.addTab(self.printers_tab,
                         QIcon.fromTheme("printer"), "Printers")
        self.tabs.addTab(self.print_tab,
                         QIcon.fromTheme("document-print"), "Print")
        self.tabs.addTab(self.jobs_tab,
                         QIcon.fromTheme("document-properties"), "Jobs")
        self.tabs.addTab(self.scan_tab,
                         QIcon.fromTheme("scanner"), "Scan")
        self.tabs.currentChanged.connect(self._on_tab_changed)
        self.setCentralWidget(self.tabs)
        self.statusBar().showMessage("Ready.")

    def _set_status(self, message: str):
        self.statusBar().showMessage(message)

    def _on_tab_changed(self, _index: int):
        # Refresh only the view the user opened. Queue polling runs only on Jobs.
        self.jobs_tab.set_active(self.tabs.currentWidget() is self.jobs_tab)
        if self.tabs.currentWidget() is self.printers_tab:
            self.printers_tab.refresh()
        elif self.tabs.currentWidget() is self.print_tab:
            self.print_tab.refresh_printers()
