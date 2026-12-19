"""Scanning via SANE command-line tools (scanimage).

Needs the ``sane`` package (+ ``sane-airscan`` for network eSCL scanners).
Every function fails with a clear RuntimeError the UI can show verbatim.
"""

from __future__ import annotations

import re
import subprocess
import shutil
import tempfile
import threading
import time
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
        raise RuntimeError("scanimage is unavailable. Install SANE with: sudo pacman -S sane sane-airscan") from e
    except subprocess.TimeoutExpired as e:
        raise RuntimeError("Scanner discovery timed out. Check that the scanner is reachable, then retry.") from e
    scanners: list[Scanner] = []
    if proc.returncode != 0:
        raise RuntimeError((proc.stderr or proc.stdout or "Could not discover scanners.").strip())
    for line in proc.stdout.splitlines():
        m = re.search(r"device\s+`([^']+)'\s+is\s+(.*)", line)
        if m:
            scanners.append(Scanner(device=m.group(1), label=m.group(2).strip()))
    return _dedup_scanners(scanners)


def validate_device(device: str, label: str = "") -> Scanner:
    """Check that SANE can open a manually entered device identifier."""
    if not device.strip():
        raise RuntimeError("Enter a SANE device identifier.")
    try:
        proc = subprocess.run(["scanimage", "-d", device, "-A"],
                              capture_output=True, text=True, timeout=20)
    except FileNotFoundError as e:
        raise RuntimeError("scanimage is unavailable. Install SANE with: sudo pacman -S sane") from e
    except subprocess.TimeoutExpired as e:
        raise RuntimeError("The scanner did not respond within 20 seconds.") from e
    if proc.returncode != 0:
        raise RuntimeError((proc.stderr or proc.stdout or "SANE could not open that device.").strip())
    return Scanner(device=device.strip(), label=label.strip() or device.strip())


def scan(device: str, mode_label: str, resolution: int, out_png: str | Path,
         cancel_event: threading.Event | None = None, progress=None) -> Path:
    """Scan one page to a PNG file. Returns the path."""
    mode = SCAN_MODES.get(mode_label, "Color")
    out = Path(out_png)
    out.parent.mkdir(parents=True, exist_ok=True)
    args = ["scanimage", "-d", device, "--format=png", "--mode", mode,
            "--resolution", str(resolution)]
    started = time.monotonic()
    try:
        with open(out, "wb") as image, tempfile.TemporaryFile(mode="w+t") as errors:
            try:
                proc = subprocess.Popen(args, stdout=image, stderr=errors, text=True)
            except FileNotFoundError as e:
                raise RuntimeError("scanimage is unavailable. Install SANE with: sudo pacman -S sane sane-airscan") from e
            if progress:
                progress("Scanning…")
            while proc.poll() is None:
                if cancel_event and cancel_event.is_set():
                    proc.terminate()
                    try:
                        proc.wait(timeout=2)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                        proc.wait()
                    raise RuntimeError("Operation cancelled.")
                if time.monotonic() - started > 300:
                    proc.kill()
                    proc.wait()
                    raise RuntimeError("Scanning timed out after 5 minutes. Try a lower resolution or check the connection.")
                time.sleep(0.5)
            errors.seek(0)
            error_text = errors.read()
    except Exception:
        out.unlink(missing_ok=True)
        raise
    if proc.returncode != 0 or not out.exists() or out.stat().st_size == 0:
        raise RuntimeError((error_text or "scanimage failed").strip())
    return out


def copy_scan(source: str | Path, destination: str | Path) -> Path:
    """Copy large scan files without loading the full image into memory."""
    out = Path(destination)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(source, "rb") as src, open(out, "wb") as dst:
        shutil.copyfileobj(src, dst, length=1024 * 1024)
    return out


def png_to_pdf(png_path: str | Path, pdf_path: str | Path) -> Path:
    """Convert a scanned PNG to PDF (via Pillow)."""
    from PIL import Image

    out = Path(pdf_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(png_path) as img:
        img.convert("RGB").save(out, "PDF", resolution=200.0)
    return out
