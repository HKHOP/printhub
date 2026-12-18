"""CUPS operations via the standard command-line tools (lp, lpstat, lpadmin).

Everything here shells out to tools that ship with CUPS itself, so the app
needs no D-Bus permissions and no vendor drivers. Two real-world failure
modes are handled on purpose:

* Printers served over ``ipps://`` whose TLS handshake is broken (seen on
  Canon firmware) — probe the endpoint and fall back to plain ``ipp://``
  with the driverless IPP Everywhere driver.
* PDFs that print blank through CUPS's PDF filter — render pages to PNG
  with ``pdftoppm`` and print the images instead.
"""

from __future__ import annotations

import re
import socket
import ssl
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import unquote, urlparse

# --------------------------------------------------------------------------
# small subprocess helpers
# --------------------------------------------------------------------------


def _run(args: list[str], timeout: int = 60) -> subprocess.CompletedProcess:
    return subprocess.run(args, capture_output=True, text=True, timeout=timeout)


def _run_checked(args: list[str], timeout: int = 60) -> str:
    proc = _run(args, timeout)
    if proc.returncode != 0:
        msg = (proc.stderr or proc.stdout or "").strip()
        raise RuntimeError(msg or f"Command failed: {' '.join(args)}")
    return proc.stdout


def _clean_queue_name(name: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_-]", "-", name).strip("-")
    return cleaned or "Printer"


# --------------------------------------------------------------------------
# data model
# --------------------------------------------------------------------------


@dataclass
class Printer:
    name: str
    state: str = ""          # e.g. "idle", "printing", "disabled"
    accepting: bool = True
    is_default: bool = False


@dataclass
class Job:
    job_id: str              # e.g. "Canon-G3060-4"
    user: str = ""
    size: int = 0
    submitted: str = ""


@dataclass
class DiscoveredPrinter:
    name: str                # human name from mDNS, e.g. "Canon G3060 series"
    uri: str                 # CUPS device URI to use (already ipps-fixed)
    secure_uri: str = ""     # original ipps uri, if any


# --------------------------------------------------------------------------
# queues: list / default / add / remove
# --------------------------------------------------------------------------


def default_printer_name() -> str:
    proc = _run(["lpstat", "-d"])
    if proc.returncode != 0:
        return ""
    # "system default destination: Canon-G3060"
    return proc.stdout.split(":", 1)[-1].strip()


def list_printers() -> list[Printer]:
    """List CUPS queues with a best-effort state string."""
    default = default_printer_name()
    proc = _run(["lpstat", "-p"])
    printers: dict[str, Printer] = {}
    for line in proc.stdout.splitlines():
        line = line.strip()
        if not line.lower().startswith("printer"):
            continue
        m = re.match(r"printer\s+(\S+)\s+is\s+(.+?)(?:\.|\s+enabled|\s+disabled|$)", line)
        if m:
            name = m.group(1)
            state = m.group(2).strip()
        else:
            m2 = re.match(r"printer\s+(\S+)", line)
            if not m2:
                continue
            name, state = m2.group(1), ""
        printers[name] = Printer(
            name=name,
            state=state,
            accepting="disabled" not in line.lower(),
            is_default=(name == default),
        )
    return list(printers.values())


def set_default_printer(name: str) -> None:
    _run_checked(["lpoptions", "-d", name])


def remove_printer(name: str) -> None:
    _run_checked(["lpadmin", "-x", name])


def add_printer(queue_name: str, device_uri: str) -> str:
    """Add a driverless (IPP Everywhere) queue. Returns the queue name."""
    queue = _clean_queue_name(queue_name)
    _run_checked(["lpadmin", "-p", queue, "-E", "-v", device_uri, "-m", "everywhere"])
    return queue


# --------------------------------------------------------------------------
# jobs
# --------------------------------------------------------------------------


def list_jobs() -> list[Job]:
    proc = _run(["lpstat", "-o"])
    jobs: list[Job] = []
    for line in proc.stdout.splitlines():
        parts = line.split()
        if len(parts) < 3:
            continue
        size = int(parts[2]) if parts[2].isdigit() else 0
        jobs.append(Job(job_id=parts[0], user=parts[1], size=size,
                        submitted=" ".join(parts[3:])))
    return jobs


def cancel_job(job_id: str) -> None:
    _run_checked(["cancel", job_id])


# --------------------------------------------------------------------------
# discovery + the broken-ipps fallback
# --------------------------------------------------------------------------


def _probe_tls(uri: str, port: int = 631, timeout: float = 4.0) -> bool:
    """True if a TLS handshake to the printer's IPP endpoint succeeds."""
    host = urlparse(uri).hostname or ""
    if not host:
        return False
    try:
        with socket.create_connection((host, port), timeout=timeout) as sock:
            ctx = ssl.create_default_context()
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE
            with ctx.wrap_socket(sock, server_hostname=host):
                return True
    except Exception:
        return False


def _display_name_from_uri(uri: str) -> str:
    parsed = urlparse(uri)
    # netloc (unlike .hostname) preserves case: "Canon%20G3060..."
    host = parsed.netloc.split("@")[-1].split(":")[0] or parsed.path.strip("/") or uri
    for suffix in ("._ipps._tcp.local", "._ipp._tcp.local", "._tcp.local"):
        if host.endswith(suffix):
            host = host[: -len(suffix)]
            break
    return unquote(host) or "Printer"


def discover_printers() -> list[DiscoveredPrinter]:
    """Find network printers via CUPS backends; fix broken ipps endpoints."""
    proc = _run(["lpinfo", "-v"], timeout=30)
    found: dict[str, DiscoveredPrinter] = {}
    for line in proc.stdout.splitlines():
        parts = line.split()
        if len(parts) < 2 or parts[0] != "network":
            continue
        uri = parts[1]
        if "._ipp._tcp" not in uri and "._ipps._tcp" not in uri:
            continue
        name = _display_name_from_uri(uri)
        is_secure = uri.startswith("ipps://") or "._ipps._tcp" in uri
        entry = found.setdefault(name, DiscoveredPrinter(name=name, uri="", secure_uri=""))
        if is_secure:
            entry.secure_uri = uri
        elif not entry.uri:
            entry.uri = uri
    for entry in found.values():
        if entry.secure_uri and not entry.uri:
            # Prefer the secure endpoint only if its TLS actually works.
            if _probe_tls(entry.secure_uri):
                entry.uri = entry.secure_uri
            else:
                entry.uri = entry.secure_uri.replace("ipps://", "ipp://", 1).replace(
                    "._ipps._tcp", "._ipp._tcp", 1
                )
    return [e for e in found.values() if e.uri]


def add_discovered(printer: DiscoveredPrinter) -> str:
    """Add a discovered printer; retry over plain IPP if the first try fails."""
    queue = _clean_queue_name(printer.name)
    try:
        return add_printer(queue, printer.uri)
    except RuntimeError:
        plain = printer.uri.replace("ipps://", "ipp://", 1).replace(
            "._ipps._tcp", "._ipp._tcp", 1)
        if plain == printer.uri:
            raise
        return add_printer(queue, plain)


# --------------------------------------------------------------------------
# printing
# --------------------------------------------------------------------------


def render_pdf_pages(pdf_path: str | Path, dpi: int = 200,
                     work_dir: str | Path | None = None) -> list[str]:
    """Render every PDF page to PNG. Returns sorted page image paths."""
    out_dir = Path(work_dir) if work_dir else Path(tempfile.mkdtemp(prefix="printhub-"))
    out_dir.mkdir(parents=True, exist_ok=True)
    prefix = out_dir / "page"
    _run_checked(["pdftoppm", "-png", "-r", str(dpi), str(pdf_path), str(prefix)],
                 timeout=300)
    return [str(p) for p in sorted(out_dir.glob("page-*.png"))]


def build_print_files(files: list[str], render_pdfs: bool,
                      reverse_order: bool) -> tuple[list[str], tempfile.TemporaryDirectory | None]:
    """Expand PDFs to page images when requested; apply tray order flip."""
    tmp: tempfile.TemporaryDirectory | None = None
    expanded: list[str] = []
    for f in files:
        if render_pdfs and f.lower().endswith(".pdf"):
            if tmp is None:
                tmp = tempfile.TemporaryDirectory(prefix="printhub-pdf-")
            expanded.extend(render_pdf_pages(f, work_dir=tmp.name))
        else:
            expanded.append(f)
    if reverse_order:
        expanded.reverse()
    return expanded, tmp


def print_files(files: list[str], destination: str, copies: int = 1,
                color: bool = True, media: str | None = None,
                fit_to_page: bool = True) -> str:
    """Submit files to CUPS with `lp`. Returns the job id line."""
    if not files:
        raise RuntimeError("No files to print.")
    args = ["lp", "-d", destination, "-n", str(max(1, copies)),
            "-o", "print-color-mode=" + ("color" if color else "monochrome")]
    if media:
        args += ["-o", f"media={media}"]
    if fit_to_page:
        args += ["-o", "fit-to-page"]
    args += list(files)
    out = _run_checked(args, timeout=300)
    return out.strip()
