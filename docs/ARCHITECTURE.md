# PrintHub — Architecture

Design principle: **thin GUI over boring, reliable system tools.** CUPS and
SANE already do the hard work; the app's job is to make them one-window simple
and to paper over the two known failure modes (broken `ipps://` endpoints,
blank-output PDFs).

## Layers

```
┌──────────────────────────────────────────────┐
│  UI  (src/printhub/ui/)                      │
│  Qt6 Widgets (PyQt6) + Breeze style/icons,   │
│  one window, 4 tabs:                         │
│  Printers │ Print │ Jobs │ Scan              │
└──────────────┬───────────────────────────────┘
               │  plain python calls + signals
┌──────────────▼───────────────────────────────┐
│  Core  (src/printhub/core/)                  │
│  printers.py  CUPS queues, add/set-default   │
│  printjob.py  lp options, render fallback    │
│  scanner.py   SANE device list + scan caps   │
│  discover.py  mDNS/IPP discovery, ipps fix   │
│  subprocess wrappers around system tools     │
└──────────────┬───────────────────────────────┘
               │  CLI + D-Bus where available
┌──────────────▼───────────────────────────────┐
│  System                                    │
│  CUPS (lp/lpstat, ipp                 )    │
│  poppler pdftoppm · ghostscript · SANE     │
└──────────────────────────────────────────────┘
```

## Modules (planned)

| File | Responsibility |
|---|---|
| `core/printers.py` | list queues/states (`lpstat`), set default (`lpoptions -d`), add/remove queue (`lpadmin`) |
| `core/discover.py` | find network printers (`lpinfo -v`), detect broken `ipps://` (probe TLS) and fall back to `ipp://` + driverless `-m everywhere` |
| `core/printjob.py` | build `lp` invocation (copies, color, media incl. `A4.Borderless`, fit-to-page); PDF→PNG render fallback via `pdftoppm`; progress polling |
| `core/scanner.py` | `scanimage -L`, mode/resolution caps (`scanimage -d … --help`), scan to temp file, save PNG/PDF |
| `ui/mainwindow.py` | window shell, tab wiring, drag-and-drop file targets |
| `ui/printers_tab.py` | queue list, add-printer flow, set-default |
| `ui/print_tab.py` | file picker, options, Print button |
| `ui/jobs_tab.py` | queue watcher (poll `lpstat -o`), cancel |
| `ui/scan_tab.py` | device/mode/resolution pickers, scan + preview |

State: the app is stateless between runs — CUPS/SANE own all persistent state.
Preferences (last-used options) may land in `~/.config/printhub/` later.

## Known workarounds built into core

1. **Broken `ipps://` endpoint** — some Canon firmware rejects the TLS
   handshake; GUI tools then fail with a generic "CUPS Server error".
   PrintHub probes the endpoint and uses plain `ipp://` + IPP Everywhere.
2. **Blank-page PDFs** — some PDFs render empty through CUPS's PDF filter.
   PrintHub optionally renders pages with `pdftoppm` (200 dpi) and prints
   images; page order is flipped for face-up output trays.
3. **No KDE/GNOME printers module** — PrintHub doesn't depend on either;
   it talks to CUPS directly.

## Testing

- `tests/` — unit tests for option-building/feature-detection logic
  (pure functions only, no printer hardware required).
- Manual matrix on real hardware: Canon G3060 (CachyOS/KDE) first;
  contributions welcome from other models/distros.

## Packaging

- AUR package `printhub` (`packaging/aur/PKGBUILD`) — primary target.
- GitHub repo `HKHOP/printhub` — source of truth, issues, releases.
- Flatpak/AppImage: possible later, **not** in v0.1 (both complicate
  access to the host CUPS/SANE sockets).
- GUI toolkit note: switched from the originally planned GTK4/Libadwaita
  to Qt6/PyQt6 at the author's request — KDE/Breeze look is the point;
  it also runs fine elsewhere (Fusion fallback style).
