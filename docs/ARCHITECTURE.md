# PrintHub — Architecture

PrintHub is a small Qt6 desktop frontend around the system CUPS and SANE tools.
It keeps printer/scanner state in those services and does not reimplement them.

## Layers

- `src/printhub/core/cups.py`: queue and job operations, IPP discovery/fallback,
  PDF rendering and `lp` submission.
- `src/printhub/core/scanner.py`: scanner discovery, scans, and image export.
- `src/printhub/ui/scanners_tab.py`: SANE discovery and app-managed device list.
  Saved scanner names and the PrintHub default live in `QSettings`; SANE owns
  the actual backends and device configuration.
- `src/printhub/ui/`: five PyQt6 tabs, with blocking discovery and long-running
  print/scan work delegated to worker threads.
PDF rendering reports page progress and can be cancelled; scan progress is
indeterminate because SANE backends do not provide a consistent percentage.
Cancelling stops the active system process and removes partial scan/PDF output.
- `src/printhub/app.py`: application setup and KDE/Breeze style selection.

The Scanners tab discovers SANE devices and lets users add/remove devices and
choose a PrintHub default. Manual identifiers are checked with `scanimage -A`.
The Scan tab uses the saved devices and selected default. Jobs are polled every
five seconds while the Jobs tab is active. Other tabs
refresh their relevant lists when opened. CUPS and SANE own persistent state;
PrintHub currently stores no preferences.

## Known workarounds

1. Broken `ipps://` endpoints: discovery probes TLS and retries over plain IPP
   when a secure connection is unavailable.
2. Blank-page PDFs: users can opt in to `pdftoppm` rendering before printing.
   Rendering takes extra time and temporary disk space.
3. Face-up tray ordering: the print tab offers reverse-order submission.

## Packaging

The primary target is Arch/CachyOS via `packaging/aur/PKGBUILD`. The GUI uses
PyQt6; CUPS, Poppler, Ghostscript and SANE provide the external commands.
`sane-airscan` is optional for network scanners using AirScan/eSCL.
