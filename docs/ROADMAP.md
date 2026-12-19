# PrintHub — Roadmap

## Current release

v0.1.5 implements the Printers, Print, Jobs, Scanners, and Scan tabs. Network discovery,
queue mutations, printing, scanning, and device refreshes run in background
workers. Jobs poll only while their tab is open.

## Next

- Remember commonly used print options per printer.
- Improve printer discovery hints for sleeping printers and subnet issues.
- Add translations, including Arabic.
- Gather hardware reports across HP, Epson, and Brother devices.

## Later

- Evaluate Flatpak or AppImage once host CUPS/SANE access is well-defined.
- Optional file-manager actions for printing selected files.

## Out of scope

- Reimplementing CUPS or SANE.
- Windows/macOS support.
- Cloud printing accounts.
