# Thor Analyzer – backlog (for review)

**How to review:** put ✅ (go), ❌ (drop) or ❓ (discuss) in the *Decision* column, and
reorder if you like. Effort: **S** ≈ an evening · **M** ≈ a weekend · **L** ≈ several weekends.

## Summary

| ID | Idea | Priority | Effort | Decision |
|---|---|---|---|---|
| B-01 | First real-Thor validation + **settings diff** to map AYN keys (validation ✅ done, diff remaining) | P1 | S | |
| B-02 | Scan **history** & score timeline | P1 | M | |
| B-03 | **Emulator update checker** (installed vs latest GitHub release) | P1 | M | ✅ done |
| B-04 | **Per-emulator config audit** (RetroArch, Azahar, Dolphin, PPSSPP, NetherSX2…) | P1 | L | |
| B-05 | Auto-refresh the knowledge base (Emulation Pack JSON + OTA changelog) | P1 | S | |
| B-06 | One-click vendor fixes (performance, fan, 80 % charge limit), once B-01 verifies them | P1 | S | |
| B-07 | **BIOS checker** by MD5 (correct dumps, right place) | P2 | S | |
| B-08 | **Live monitor** while playing: temps, clocks, FPS, watts, as charts | P2 | M | |
| B-09 | **Save backup** to PC/NAS (adb pull, versioned) | P2 | M | |
| B-10 | Frontend audit: Cocoon / ES-DE system → emulator mapping | P2 | M | |
| B-11 | ROM hygiene via ES-DE `systeminfo.txt` (wrong formats, misplaced files, duplicates) | P2 | S | |
| B-12 | Storage analyser: shader caches, orphaned emulator data, largest folders | P2 | S | |
| B-13 | **Stick-drift & button test** (getevent) | P2 | M | |
| B-14 | Usage profiles: Handheld / Docked TV / Streaming box (different targets) | P2 | M | |
| B-15 | Fresh-Thor **setup wizard**: install the recommended APKs from the PC | P2 | L | |
| B-16 | Turnip / GPU driver inventory per emulator | P2 | S | |
| B-17 | French localisation (FR/EN switch) | P3 | S | |
| B-18 | Desktop packaging for Bazzite: `.desktop` entry, icon, optional Flatpak | P3 | S | |
| B-19 | Live screenshots of both screens on the Device page | P3 | S | |
| B-20 | Battery deep-dive (drain per app/game, charge history) | P3 | M | |
| B-21 | Other handhelds: Odin 2/3, Retroid Pocket 5/6, AYANEO Pocket DS | P3 | M | |
| B-22 | Knowledge base as a separate JSON repo open to community PRs | P3 | S | |
| B-23 | Scheduled Wi-Fi scan + desktop notification ("3 emulator updates") | P3 | S | |
| B-24 | CI (GitHub Actions) running the test suite | P3 | S | |

---

## P1 – highest value next

### B-01 · First real-Thor validation + settings diff
**Why:** v0.1 was built without hardware. Three things are *assumed*: where AYN stores
the firmware version (we search `*ota.version*` and build ids), the vendor keys inherited
from the Odin 2 (`performance_mode`, `fan_mode`…), and the exact `dumpsys display`
format on the Thor's dual panels.
**What:** scan your Thor, then add a **"Diff with previous scan"** view on the Advanced
page. Change one thing on the console (e.g. fan Quiet → Sport), rescan, and see exactly
which keys changed. That's how we confirm or remove the "inferred" badges.
**Done when:** firmware version detected on a real unit, each vendor key confirmed or corrected
in `catalog.VENDOR_KEYS`, and the demo fixture updated with real formats.

### B-02 · Scan history & score timeline
Save every scan to `~/.local/share/thor-analyzer/history/*.json`. Overview gets a small
score sparkline and a "what changed since last time" list (apps added/removed/updated,
settings changed, firmware bumped). Diff code is shared with B-01.

### B-03 · Emulator update checker
For each installed emulator we know the GitHub repo (from the Emulation Pack). Compare
`versionName` with the latest release and show "5 updates available". Opt-in network
call, cached for 6 h, works without a GitHub token. *Question:* show it only as info, or
let it count toward the score?

### B-04 · Per-emulator configuration audit ⭐
Biggest jump in "is my setup *really* optimal". Over adb, the shell user can read
`/sdcard/Android/data/<pkg>/files/…`, so we can parse:
- **RetroArch** `retroarch.cfg`: BIOS dir = `roms/bios`, Vulkan driver, quit/save hotkeys, auto-save state.
- **Azahar** `config.ini`: Landscape = Single Screen, Secondary = Bottom Screen, async shaders, resolution.
- **Dolphin** `Dolphin.ini`/`GFX.ini`: backend, fallback region NTSC-U, cheats/save states.
- **PPSSPP** `ppsspp.ini`: Vulkan, 4× rendering resolution.
- **NetherSX2/ARMSX2**: upscale 2.5× (1080p), renderer.
- **WatermelonDS**: soft input invisible, hotkeys.

Each emulator becomes a card with its own mini-score and "how to" steps. Optional later:
one-click write of a single key, with backup and undo.

### B-05 · Auto-refresh the knowledge base
Fetch the latest Obtainium Emulation Pack JSON (new forks and package ids) and the OTA
changelog (latest firmware number) at startup, with an offline fallback to the bundled
`catalog.py` and "knowledge updated on <date>" in the footer. This keeps the app current
without code releases.

### B-06 · One-click vendor fixes
After B-01 verifies the keys: "Set fan to Smart", "Enable 80 % charge limit" and a
per-game "performance preset". Same confirm + undo flow as today. If writing a key doesn't
wake AYN's service (possible), drop this item.

## P2 – strong additions

### B-07 · BIOS checker
Compute MD5s on the device (`md5sum`, toybox) for files in `roms/bios` and compare
with known-good hashes (PS1 scph*, PS2, Sega CD, Saturn, GBA, DC). Report missing,
wrong-region and corrupt dumps. Only hashes are stored; no BIOS is distributed.

### B-08 · Live monitor
A "Monitor" page that polls every second while you play: CPU/GPU temps, cluster clocks,
battery current/watts, thermal status, FPS (SurfaceFlinger), drawn as small line charts.
Useful for tuning the custom fan curve and spotting throttling per game.

### B-09 · Save backup
Pull emulator save folders (RetroArch saves/states, Dolphin GC/Wii, PPSSPP SAVEDATA,
NetherSX2 memcards, Azahar, Eden) into dated folders on the PC, or straight to your NAS
share. Restore button. Pairs well with B-23.

### B-10 · Frontend audit
Read Cocoon / ES-DE settings and check each system points at the recommended emulator.
The guides flag this pitfall: GBA defaulting to VBA Next, arcade to plain MAME 2003.

### B-11 · ROM hygiene
Each ES-DE folder has a `systeminfo.txt` listing accepted extensions. Use it to flag
unsupported files (e.g. `.7z` in `psx`), games in the wrong folder, `.bin` without `.cue`,
multi-disc games without `.m3u`, and the same game on both internal and SD.

### B-12 · Storage analyser
Largest folders, emulator shader caches you can clear, data left behind by uninstalled
emulators (yuzu → Eden migrations leave GBs), and estimated savings from CHD/RVZ conversion.

### B-13 · Stick-drift & button test
Read `getevent` for 5 s while the sticks are untouched: measure drift and recommend a
deadzone. Interactive button tester mirrored on the PC screen.

### B-14 · Usage profiles
Choose *Handheld*, *Docked TV* or *Streaming box*. Targets change (e.g. docked: charge
separation on, Xbox layout for streaming, 60 Hz). The score is computed per profile.

### B-15 · Fresh-Thor setup wizard
For a new or factory-reset Thor: download the recommended APKs from their GitHub releases
on the PC and `adb install` them in one go (Obtainium first), then push the ES-DE folder
template to the SD card. Turns a 2-hour setup into about 10 minutes.

### B-16 · GPU driver inventory
List the custom Turnip drivers installed in Eden / Azahar / NetherSX2-Turnip driver folders,
their versions, and whether a newer recommended one exists.

## P3 – nice to have

- **B-17 French UI**: string table + FR/EN toggle (the code is already structured for it).
- **B-18 Bazzite integration**: `install.sh` that adds a `.desktop` launcher with icon to the app menu; optional Flatpak later.
- **B-19 Screens preview**: `adb exec-out screencap -d <id>` for both panels on the Device page.
- **B-20 Battery deep-dive**: `dumpsys batterystats` summary (drain per app, screen-on time, charge history).
- **B-21 Other handhelds**: per-device profiles; most rules are generic Android-handheld rules already.
- **B-22 Community knowledge base**: move `catalog.py` data to versioned JSON in its own repo.
- **B-23 Scheduled checks**: systemd user timer runs a headless scan over Wi-Fi and sends a desktop notification.
- **B-24 CI**: GitHub Actions on push (the suite already runs headless with a fake adb).

---

## Known limitations (inputs for B-01)

- ✅ Validated on a real Thor Pro (fw 1.0.0.377, 2026-10-15): firmware is in `ro.fota.version`, the SoC
  reports `QCS8550` (variant detection fixed), and the vendor keys exist. Their *value meanings* are still Odin-derived.
- Still unverified: what each `performance_mode` / `fan_mode` value means on the Thor (toggle it, rescan, compare). This is what the diff view is for.
- The charge-limit key is unknown (there's a Quick Settings tile, but no `charging_limit*` setting until it's changed?).
- `xyz.aethersx2.android` is shared by NetherSX2 and the abandoned AetherSX2; we can't tell them apart yet (maybe by `versionName`).
- "Latest firmware" is v1.0.0.377 from the community changelog; newer OTAs may exist.

## Open questions for you

1. Do you play Switch / Wii U / PC games on the Thor? (This affects what counts as a "core" system.)
2. ~~Should network features be on by default?~~ Decided with B-03: opt-in (button, plus an optional auto-check after each scan); doesn't affect the score.
3. NAS backups (B-09): which share/protocol? (SMB on the Synology?)
4. UI language: keep English, or French first?
