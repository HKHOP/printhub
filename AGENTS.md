# PrintHub — project memory (per-project, lives with the code)

One-window GTK4/Libadwaita app: CUPS printers list/default, print
docs/images/PDFs, SANE scan. Built because on CachyOS/KDE the standard
tools failed: Print Settings GUI died with "CUPS Server error" (broken
`ipps://` TLS endpoint on the Canon), no KDE printers KCM, no way to print
files from a hub app, scanner stack missing.

Key facts / decisions:

- Target printer: **Canon G3060** — works today via driverless IPP
  Everywhere over plain `ipp://` (the `ipps://` TLS handshake is broken in
  Canon firmware). Queue name `Canon-G3060`, set as default.
- Hard-won workaround: some PDFs print **blank** via CUPS's PDF filter →
  render with `pdftoppm -r 200` and print images
  (`-o media=A4.Borderless -o fit-to-page`). Face-up trays reverse order —
  flip pages in the app.
- Stack stays thin: Python + **Qt6/PyQt6 with Breeze style/icons**
  (KDE look was the author's explicit request; switched from planned
  GTK4), wraps `lp`/`lpstat`, `pdftoppm`, Ghostscript, `scanimage`.
  No CUPS/SANE reimplementation. AUR dep: `python-pyqt6` (+ `pillow`).
- Publish plan: GitHub `HKHOP/printhub` + AUR `printhub`
  (`packaging/aur/PKGBUILD` stub). License MIT (to confirm at release).
- Structure: `src/printhub/{core,ui}/`, `docs/`, `packaging/aur/`, `tests/`.
  See `docs/ARCHITECTURE.md` and `docs/ROADMAP.md`.
- Dev machine: CachyOS, KDE Plasma 6, GTX 1650. Scanner backend:
  `sane` + `sane-airscan` installed 2026-12-18 (network eSCL scan pending
  printer-side check; printer was powered off during v0.1 dev).
- v0.1.0 implemented 2026-12-18: all four tabs (Printers/Print/Jobs/Scan),
  background workers, smoke test via `PRINTHUB_SMOKE_TEST=1` +
  `QT_QPA_PLATFORM=offscreen`. Local run needs `python-pyqt6`
  (system) or a venv with PyQt6 (dev `.venv/`, gitignored).
