"""Persistent app-managed SANE device list and default scanner."""

from __future__ import annotations

import json

from PyQt6.QtCore import QSettings


def managed_scanners() -> dict[str, str]:
    raw = QSettings().value("scanners/managed", "{}", type=str)
    try:
        value = json.loads(raw)
    except (TypeError, json.JSONDecodeError):
        return {}
    return {str(device): str(label) for device, label in value.items()
            if device and label} if isinstance(value, dict) else {}


def save_managed_scanners(scanners: dict[str, str]) -> None:
    QSettings().setValue("scanners/managed", json.dumps(scanners, ensure_ascii=False))


def default_scanner() -> str:
    return str(QSettings().value("scanners/default", "", type=str))


def save_default_scanner(device: str) -> None:
    QSettings().setValue("scanners/default", device)
