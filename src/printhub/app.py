"""Application entry point. KDE-first styling: Breeze when available."""

from __future__ import annotations

import os
import sys

from PyQt6.QtCore import QTimer
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QApplication, QStyleFactory

from . import __app_name__
from .ui.main_window import MainWindow


def _pick_style(app: QApplication) -> None:
    styles = [s.lower() for s in QStyleFactory.keys()]
    if "breeze" in styles:
        app.setStyle("Breeze")
    elif "fusion" in styles:
        app.setStyle("Fusion")


def main(argv: list[str] | None = None) -> int:
    app = QApplication(argv if argv is not None else sys.argv[:1])
    app.setApplicationName(__app_name__)
    app.setOrganizationName("HKHOP")
    app.setDesktopFileName("printhub")
    QIcon.setThemeName("breeze")
    _pick_style(app)

    window = MainWindow()
    window.show()

    # Headless smoke test hook (used by CI / `make smoke`):
    #   PRINTHUB_SMOKE_TEST=1 printhub
    if os.environ.get("PRINTHUB_SMOKE_TEST"):
        QTimer.singleShot(2500, app.quit)

    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
