# PrintHub — Roadmap

## v0.1 — "It prints, it scans" (first public release)

- [x] Project structure + naming + docs (no code yet, by design)
- [ ] Skeleton: GTK4/Libadwaita window, 4 tabs, app icon, `.desktop` entry
- [ ] **Printers tab**: list CUPS queues + states, set default, add queue
      (driverless `everywhere`, automatic broken-`ipps` fallback)
- [ ] **Print tab**: file picker (PDF/image/text), copies, color/B&W,
      A4 + A4 Borderless, fit-to-page, PDF→images fallback with page-order fix
- [ ] **Jobs tab**: live queue, cancel
- [ ] **Scan tab**: SANE device list, mode/resolution, scan → preview → save PNG/PDF
- [ ] Smoke-tested on Canon G3060 (CachyOS, KDE Plasma 6)
- [ ] AUR package `printhub` submitted; GitHub repo public

## v0.2 — polish

- Drag-and-drop files anywhere in the window
- Printer ink/maintenance info where IPP exposes it (often `-2`/unknown — show honestly)
- Remember last print options per printer
- Better discovery errors ("printer is asleep / on another subnet" hints)
- Translations scaffolding (gettext) — Arabic welcome 🇮🇶

## v1.0 — "default on every Arch desktop"

- Flatpak or AppImage decision (needs CUPS/SANE socket access solved)
- More hardware reports (HP, Epson, Brother — the `ipps` bug is not Canon-only)
- Optional: print from Dolphin/Nautilus right-click via `.desktop` actions

## Explicitly out of scope

- Reimplementing CUPS or SANE — we wrap them, not replace them
- Windows/macOS support
- Cloud printing accounts
