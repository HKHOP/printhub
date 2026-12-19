# PrintHub

**One window for your printer:** list CUPS printers, set the default, print
documents/images/PDFs, and scan — without fighting broken GUI dialogs.

Born from a real headache: a Canon G3060 on CachyOS/KDE where the standard
print settings app died with "CUPS Server error", no KDE Printers module was
installed, the direct PDF print came out blank, and there was no scanner
software at all. PrintHub wraps the reliable command-line plumbing
(`lp`/`lpstat`/CUPS, `pdftoppm`, Ghostscript, `scanimage`/SANE) in one
simple Qt6/PyQt6 interface with Breeze styling on KDE.

<!-- Badges will land once the GitHub repo is public. -->

## Why

- GNOME/KDE printer settings manage queues but **can't print files**.
- Vendor apps (Canon PRINT, HP Smart…) don't exist for Linux, and Canon's
  Linux drivers don't cover scanning on many models.
- Some printers ship a broken secure IPP endpoint (`ipps://` TLS handshake
  fails) which makes GUI printer setup crash with a generic CUPS error.
  PrintHub detects this and falls back to plain IPP automatically.
- Some PDFs print **blank** through CUPS's PDF filter. An optional fallback
  renders pages to images (`pdftoppm`) for those files.

## Features (v0.1)

- [x] **Printers tab** — all CUPS queues with state; set default in one click;
      add/delete queues (driverless *IPP Everywhere*, automatic broken-`ipps`
      fallback)
- [x] **Print tab** — pick files (PDF, images, text), copies, color/B&W,
      A4 / **A4 Borderless**, fit-to-page; optional PDF-as-images fallback
- [x] **Jobs tab** — live queue; cancel jobs
- [x] **Scanners tab** — discover SANE devices, add/remove devices, and set
      PrintHub's default scanner
- [x] **Scan tab** — scan via SANE (AirScan/eSCL), preview, save PNG/PDF
- [x] Works on any CUPS + SANE system, KDE or GNOME — Qt6/Breeze styling
      so it looks native on KDE

## Requirements

| Runtime dependency | Why |
|---|---|
| `cups` | printing (`lp`, `lpstat`) |
| `poppler` | `pdftoppm` PDF rendering |
| `ghostscript` | CUPS raster filter |
| `sane` | scanning (`scanimage`) |
| `sane-airscan` | network AirScan/eSCL scanners (optional) |
| `python-pyqt6`, `breeze` | GUI (Qt6; Breeze style/icons on KDE) |
| `pillow` | scan → PDF conversion |

## Install

### Arch / CachyOS (AUR)

```sh
paru -S printhub        # or yay -S printhub
```

### From source (current — until the AUR package lands)

On Arch/CachyOS:

```sh
sudo pacman -S --needed python-pyqt6 pillow
```

Then:

```sh
git clone https://github.com/HKHOP/printhub.git
cd printhub
PYTHONPATH=src python -m printhub
```

## Usage

1. Launch **PrintHub** from your app grid.
2. Your printer appears under *Printers* — if the secure endpoint is broken,
   PrintHub adds it via plain IPP automatically.
3. Drop/select a file in *Print*, choose options, hit **Print**.
4. *Scan* tab: pick resolution/mode, scan, preview, save.

## Project status

See [`docs/ROADMAP.md`](docs/ROADMAP.md). Current release: v0.1.5.

## License

MIT — see [`LICENSE`](LICENSE). (Pending final confirmation before first
public release.)

## Credits

Created by HKHOP after switching a full Windows-to-Linux migration,
with the help of his local AI assistant. Printer: Canon PIXMA G3060.
