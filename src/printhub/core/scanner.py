"""Scanning via SANE command-line tools (scanimage).

Needs the ``sane`` package (+ ``sane-airscan`` for network eSCL scanners).
Every function fails with a clear RuntimeError the UI can show verbatim.
"""

from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Scanner:
    device: str              # e.g. "airscan:e1:Canon G3060 ..."
    label: str               # human description from scanimage -L


SCAN_MODES = {
    "Color": "Color",
    "Grayscale": "Gray",
    "Black & white": "Lineart",
}
SCAN_RESOLUTIONS = [100, 200, 300, 600]


def _host_of(s: Scanner) -> str | None:
    """IP/hostname for network scanners, from device id or label."""
    if s.device.startswith("escl:"):
        host = re.sub(r"^escl:https?://", "", s.device).split("/")[0]
        return re.sub(r":\d+$", "", host) or None
    m = re.search(r"ip=([\d.]+)", s.label)
    return m.group(1) if m else None


def _model_key(label: str) -> str:
    s = re.sub(r"ip=[\d.:]+", "", label.lower())
    s = re.sub(r"\b(a|an|the|platen|scanner|escl|via)\b", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def _dedup_scanners(scanners: list[Scanner]) -> list[Scanner]:
    """One physical scanner shows up twice (``escl:`` native + ``airscan:``).

    Prefer the ``airscan:`` device (stable, works first try) and drop the
    ``escl:`` duplicate — Canon's eSCL endpoint rejects scanimage's open
    with "Invalid argument" (verified live on a G3060). Network twins are
    paired by host/IP, everything falls back to the model name.
    """
    by_key: dict[str, Scanner] = {}
    for s in scanners:
        host = _host_of(s)
        key = f"host:{host}" if host else _model_key(s.label) or s.device
        prev = by_key.get(key)
        if prev is None or (prev.device.startswith("escl:")
                            and s.device.startswith("airscan:")):
            by_key[key] = s
    return list(by_key.values())


def list_scanners() -> list[Scanner]:
    try:
        proc = subprocess.run(["scanimage", "-L"], capture_output=True,
                              text=True, timeout=60)
    except FileNotFoundError as e:
        raise RuntimeError(
            "SANE is not installed. Install it with: "
            "sudo pacman -S sane sane-airscan"
        ) from e
    scanners: list[Scanner] = []
    for line in proc.stdout.splitlines():
        m = re.search(r"device\s+`([^']+)'\s+is\s+(.*)", line)
        if m:
            scanners.append(Scanner(device=m.group(1), label=m.group(2).strip()))
    return _dedup_scanners(scanners)


def scan(device: str, mode_label: str, resolution: int, out_png: str | Path) -> Path:
    """Scan one page to a PNG file. Returns the path."""
    mode = SCAN_MODES.get(mode_label, "Color")
    out = Path(out_png)
    out.parent.mkdir(parents=True, exist_ok=True)
    args = ["scanimage", "-d", device, "--format=png", "--mode", mode,
            "--resolution", str(resolution)]
    with open(out, "wb") as fh:
        proc = subprocess.run(args, stdout=fh, stderr=subprocess.PIPE,
                              text=True, timeout=300)
    if proc.returncode != 0 or not out.exists() or out.stat().st_size == 0:
        raise RuntimeError((proc.stderr or "scanimage failed").strip())
    return out


def png_to_pdf(png_path: str | Path, pdf_path: str | Path) -> Path:
    """Convert a scanned PNG to PDF (via Pillow)."""
    from PIL import Image

    out = Path(pdf_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(png_path) as img:
        img.convert("RGB").save(out, "PDF", resolution=200.0)
    return out
