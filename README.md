# Thor Analyzer

Audit an **AYN Thor** over adb (USB or Wi-Fi) and compare it with what the community's best
setup guides recommend: firmware, specs, settings, installed emulators and your game library.
It gives you a score, explains every recommendation with its source, and offers one-click
fixes (with undo) for safe settings.


## Quick start

```bash
cd ~/thor-analyzer
python3 thor_analyzer.py        # opens http://127.0.0.1:8642
```

- No dependencies beyond Python 3.9+. adb is downloaded for you with one click if missing.
- The tutorial starts on first launch (reopen it with **?**).
- No console nearby? Click **Explore with demo data**.

## What it checks

| Area | Examples |
|---|---|
| Firmware & system | Thor variant (Lite/Base/Pro/Max), OTA version vs latest known, Android & security patch |
| Performance | performance & fan mode, CPU caps, thermal throttling, GPU driver, refresh rate |
| Android settings | animation scales, screen timeout, Do Not Disturb, controller layout, charge limit |
| Apps & emulators | Obtainium, best-in-class emulator per system, outdated forks (yuzu, Lime3DS, Citra…), known security fixes (Azahar), frontend, file manager |
| Game library | ES-DE folders, games with no emulator, bootable 3DS dumps, CHD/RVZ, BIOS & Switch keys |
| ROM hygiene | renamed games whose saves no longer load, BIOS outside `roms/bios`, formats frontends hide, `.bin` without `.cue`, `.m3u`, duplicates, junk |
| Storage | biggest folders, app data and caches, Download leftovers, data of uninstalled apps, compression estimate |
| Health | battery health/capacity/temperature, storage headroom, microSD |
| Backups | one-click save backup to your PC or NAS, restore with an automatic safety copy |

## Docs

- [User guide](docs/USER_GUIDE.md): connecting over USB/Wi-Fi, reading results, troubleshooting
- [Recommendations](docs/RECOMMENDATIONS.md): the researched "best Thor config", with sources
- [Architecture](docs/ARCHITECTURE.md): code map, API, adding checks
- [Design](docs/DESIGN.md): Primer-based design tokens and component rules
- [Backlog](BACKLOG.md): next ideas, waiting for review

## Tests

```bash
python3 -m unittest discover -s tests -t .
```

## Privacy

Local only: the server listens on 127.0.0.1 and nothing is uploaded. Scans are read-only;
only the whitelisted fixes you confirm change anything, and each can be undone.
