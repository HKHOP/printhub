# PrintHub — project memory

PrintHub is a one-window Qt6/PyQt6 app with KDE Breeze styling. It manages CUPS
printers/defaults and jobs, prints documents/images/PDFs, and scans through SANE.
The project wraps system tools; it does not reimplement CUPS or SANE.

## Device and implementation facts

- Target printer: **Canon G3060**. Driverless IPP Everywhere works over plain
  `ipp://`; the Canon firmware's `ipps://` TLS handshake is broken. Queue name:
  `Canon-G3060` (default on the development laptop).
- Some PDFs print blank through CUPS. In the Print tab, opt in to rendering
  pages with `pdftoppm` at 200 DPI. Face-up trays may need reverse page order.
- Stack: Python, PyQt6, Pillow; command-line tools include CUPS (`lp`, `lpstat`,
  `lpadmin`), Poppler (`pdftoppm`, `pdfinfo`), Ghostscript and SANE (`scanimage`).
- Structure: `src/printhub/{core,ui}/`, `docs/`, `packaging/aur/`, `tests/`.
  Read `docs/ARCHITECTURE.md` and `docs/ROADMAP.md` for current details.
- Dev machine: CachyOS, KDE Plasma 6, GTX 1650. `sane` and `sane-airscan`
  installed; network scanner is a Canon G3060 AirScan/eSCL device.
- Run from source with `PYTHONPATH=src python -m printhub` and system PyQt6, or
  the project `.venv/`.

## Releases and package versions

- GitHub source repository: `HKHOP/printhub`, default branch `main`.
- Current release: **v0.1.5**. Keep `pyproject.toml`,
  `src/printhub/__init__.py`, and `packaging/aur/PKGBUILD` versions aligned.
- GitHub tags/releases and the configured pacman repository are separate. A
  GitHub release does **not** publish a package into the local pacman repo.
- The PKGBUILD source is the GitHub tag archive. Update its `sha256sums` to the
  checksum of that exact generated tag archive (`sha256sum` after downloading
  `https://github.com/HKHOP/printhub/archive/refs/tags/v<VERSION>.tar.gz`).
  The v0.1.3 checksum was `740e6839c53ce24132b6684f1d5b6d16ea1117be16b282193b9c03cf97a98acd`.
  The v0.1.5 checksum is `a656bf84319d7e8e268ca3a5305ff11399d8f6e4dc654f3f48cc88891e97fa4e`.
- The PKGBUILD must install into Python's active `purelib` path (use
  `sysconfig.get_path("purelib")`), not a hard-coded `/usr/lib/python3/site-packages`.
  The hard-coded path made v0.1.3 fail to launch under Python 3.14.
- Scanner management lives in `ui/scanners_tab.py`. Managed device IDs and the
  PrintHub default are stored with `QSettings`; SANE backends remain authoritative
  for actual device access. Manual IDs are checked by `scanimage -d ID -A`.
- Pacman repository name: `printhub`. The development laptop config points to
  `file:///home/hkhop/print-hub-repo` (`/home/hkhop/print-hub-repo/printhub-repo.conf`).
  `pacman -Si printhub` reads the last synced database; after repository updates,
  the user runs `sudo pacman -Syu printhub` to sync and install/upgrade.
- To build and publish a new local repository package, from
  `packaging/aur/` run `makepkg -f --noconfirm`, then add the resulting package
  to the repo and refresh its database:

  ```sh
  cp printhub-<VERSION>-<PKGREL>-any.pkg.tar.zst /home/hkhop/print-hub-repo/
  repo-add /home/hkhop/print-hub-repo/printhub.db.tar.gz \
    /home/hkhop/print-hub-repo/printhub-<VERSION>-<PKGREL>-any.pkg.tar.zst
  ```

  The project checkout is `/home/hkhop/Documents/Projects/print-hub`; the
  repository directory is outside it, so writes there may need elevated access.
  Verify the package with `pacman -Qp <package-file>` and the repo database by
  checking `pacman -Si printhub` after a database sync.
- For future releases, publish both: push the versioned source commit/tag and
  GitHub release, then build the versioned package and update the configured
  pacman repo. Don’t tell the user to update pacman until the repo contains the
  new package/database entry.

## Package dependencies

Runtime dependencies in the local repo: `python`, `python-pyqt6`,
`python-pillow`, `cups`, `poppler`, `ghostscript`, `sane`. Optional:
`sane-airscan` for network AirScan/eSCL scanners and `cups-pdf` for print-to-PDF.
