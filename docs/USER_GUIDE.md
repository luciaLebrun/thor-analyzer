# Thor Analyzer – user guide

## 1. Start the app

```bash
cd ~/thor-analyzer
python3 thor_analyzer.py
```

Your browser opens on <http://127.0.0.1:8642>. The first time, a **5-step tutorial** walks
you through everything below. You can reopen it any time with the **?** button in the top bar.

Requirements: Python 3.9+ (already on Bazzite/Fedora). Nothing to `pip install`.

## 2. Get adb

adb (Android Debug Bridge) is Google's official tool for talking to Android devices.

- **Easiest:** on the **Connection** page, click **Download platform-tools**. It goes into
  `~/.local/share/thor-analyzer/platform-tools`. No root, nothing installed system-wide.
- Already have adb? The app finds it on your `PATH` or in `~/Android/Sdk`, or set
  `THOR_ANALYZER_ADB=/path/to/adb`.

## 3. Prepare the Thor

1. **Settings › About** → tap **Build number** 7 times → "You are now a developer!".
2. **Settings › System › Developer options**:
   - USB: enable **USB debugging**.
   - Wi-Fi: enable **Wireless debugging**.

## 4. Connect

### Over USB (fastest)
Plug the Thor in with a *data* USB-C cable and accept **Allow USB debugging?** on the Thor
(tick *Always allow*). It appears in the device menu in the top bar within a few seconds.

**Linux "no permissions"?** Your user isn't allowed to open the USB device. Either use Wi-Fi,
or add this udev rule once (it covers every Android device):

```bash
echo 'SUBSYSTEM=="usb", ENV{DEVTYPE}=="usb_device", ENV{ID_USB_INTERFACES}=="*:ff4201:*", MODE="0660", TAG+="uaccess"' \
  | sudo tee /etc/udev/rules.d/51-android.rules
sudo udevadm control --reload-rules && sudo udevadm trigger
```

### Over Wi-Fi (no cable, no udev)
1. On the Thor: **Wireless debugging › Pair device with pairing code**. Keep that dialog open.
2. In the app's **Connection** page, under **Pair**, enter the IP, *pairing* port and 6-digit code.
   (**Find my Thor on the network** can fill these in for you.)
3. Then under **Connect**, enter the IP and the port shown on the main **Wireless debugging**
   screen. It's a *different* port from the pairing one.

You only pair once. After that, Connect is enough (the port changes when Wireless debugging restarts).

## 5. Scan & read the results

Click **Scan**. It takes about 5–15 s. The scan is **read-only**: it runs `getprop`,
`settings list`, `dumpsys`, `pm list` and lists your ROM folders.

| Page | What you get |
|---|---|
| **Overview** | Optimisation score (0–100), key facts, top 5 actions, progress per area |
| **Recommendations** | Every check with *current vs recommended*, why it matters, how to fix it, and the source guide |
| **Device** | Firmware, chip, CPU clusters, GPU driver, both screens, battery health, storage, thermals |
| **Apps & emulators** | Per-system emulator coverage (best-in-class / works / outdated / missing) and every installed app with version and install source |
| **Game library** | ROM folders, game counts, formats, and which emulator handles each system |
| **Advanced** | AYN vendor settings (decoded where known), every system property and setting; Markdown/JSON export |

### How the score works
Each check has a weight: high = 3, medium = 2, low = 1. *Passed* counts fully, *To improve*
counts 40%, *Problem* counts 0. *Notes* (info) don't count; they're context like "your
performance mode is Standard", where the right value depends on the game.

### The "inferred" badge
AYN doesn't document its settings keys. The fan / performance / controller keys are decoded
using what OdinTools documented for the AYN Odin 2. They're very likely the same on the Thor,
but not verified, so the app shows them and never changes them.

## 6. Update checker

**Apps & emulators › Updates › Check for updates** compares each emulator and launcher with its
latest upstream release: GitHub releases, Dolphin's version tags, or Eden's own release feed.

| Status | Meaning |
|---|---|
| Update available | A newer release exists. Update in Obtainium, or download the APK from the release page |
| Probably an update | Rolling builds: a release came out after your last update |
| No longer updated | The project stopped publishing Android builds (e.g. DuckStation since May 2025). Keep a copy of your APK |
| Up to date / Ahead of release | You're current, or running a newer pre-release or nightly |
| Play Store | Skipped; the Play Store updates it |

- It's the **only feature that goes online**, and only when you click (or tick *Check after each scan*).
- Answers are cached for 6 hours in `~/.local/share/thor-analyzer/cache`. **Check again** bypasses the cache.
- GitHub allows 60 anonymous requests per hour. If you hit that limit, start the app with
  `GITHUB_TOKEN=<token> python3 thor_analyzer.py` (a read-only fine-grained token is enough).
- Results don't change the optimisation score, and they appear in the Markdown export.

## 7. Emulator settings

The **Emulator settings** page reads each supported emulator's own config file and checks it
against the setup guides: RetroArch (`retroarch.cfg`), Dolphin (`Dolphin.ini`, `GFX.ini`) and
ARMSX2 (`armsx2-settings.json`). Each emulator gets a card with its own mini-score, and the
findings also appear under *Recommendations › Emulator settings*.

- **Privacy:** files are filtered on the Thor and only the checked keys are transferred. Secrets in
  the same files (e.g. your RetroAchievements password and token in `retroarch.cfg`) never leave the console.
- **No config found?** Launch the emulator once so it creates its config file, then rescan.
- melonDS/WatermelonDS keep settings in private app storage, which adb can't read without root.

## 7b. Game library hygiene

**Game library** lists problems that frontends and emulators trip over, each with the files concerned:

| Check | What it catches |
|---|---|
| Saves match their game | A `.sav`/`.ml1`/`.srm` whose game was renamed (progress silently not loaded), or an older copy |
| BIOS in `roms/bios` | BIOS dumps (or zipped BIOS) sitting inside system folders |
| Formats | Files a system folder doesn't accept according to ES-DE (e.g. `.zip` in `ps2`) |
| `.bin` without `.cue`, multi-disc without `.m3u` | Disc games that won't boot, or that show once per disc |
| Duplicates, loose files, junk | Same game twice, files at the top of `ROMs/`, `__MACOSX` / `._` files |

The scan reads folder listings 6 levels deep. Nothing is renamed or deleted by the app.

## 7c. Storage

**Storage** shows the biggest folders, each app's data/media/obb/cache, the Download folder
(installers you no longer need, archives already extracted into your library), data left behind
by uninstalled apps, and a rough estimate of what CHD / RVZ / ZIP / ZCCI compression would save.
It's read-only: clean up with a file manager or **Settings › Apps**.

## 7d. Backups

**Backups** copies every emulator's saves, memory cards and save states into one dated archive on
your computer: RetroArch, Dolphin, ARMSX2, NetherSX2, WatermelonDS/melonDS, DuckStation, PPSSPP,
Azahar, Eden, Flycast, plus the saves kept next to your games. Locations marked *unverified path* come
from the emulator's documentation and are simply skipped when they don't exist.

- **Folder:** default `~/ThorBackups`. For your NAS, open the share in the file manager
  (`smb://192.168.0.25/…`) and paste the path it mounts under `/run/user/1000/gvfs/`.
- **Back up now:** about 30 s per 100 MB over Wi-Fi. Each backup is `<folder>/<model>-<serial>/<date>.tar.gz`
  plus a `.json` manifest; a normal `tar` opens it.
- **Restore…:** pick what to restore. The app first takes a **safety copy** of the current saves,
  then writes the selected files back in place (they keep their owner and dates). It refuses while
  one of the emulators involved is running, so swipe it away in Recents first. Saves created after
  the backup are kept.

## 8. AYN controls

**Device › AYN controls** switches **Performance mode** (Standard / Performance / High),
**Fan mode** (Quiet / Smart / Sport / Off) and the **80% charge limit** directly. These are the same settings as the AYN menu,
and AYN's service applies them instantly (verified on a real Thor: Sport takes the fan from about
4500 to 8700 RPM, and High raises the GPU's minimum clock from 401 to 615 MHz). The card shows the live
fan RPM, GPU clock floor and whether the kernel's charge limit is active. Every change has **Undo**, and turning the fan **Off** asks for confirmation.

## 9. One-click fixes

A few **stock Android** settings can be applied from the app (animation scales, screen
timeout). Each one asks for confirmation, records the previous value, and offers **Undo**.
Nothing else on the console is ever modified.

## 10. Demo mode

No Thor at hand? **Explore with demo data** loads a synthetic Thor Pro with a mix of good
and bad settings. Fixes work there too, and **Reset demo** restores it.

## 11. Headless / CLI

```bash
python3 thor_analyzer.py --scan <serial> --markdown > report.md   # or --scan demo
python3 thor_analyzer.py --scan <serial>                           # full JSON
python3 thor_analyzer.py --port 9000 --no-browser
```

## 12. Privacy & safety

- Server binds to `127.0.0.1` only, rejects non-localhost `Host` headers, and only accepts JSON POSTs.
- Nothing is uploaded. ROM file names stay on your computer. The update checker only sends
  public repository names to GitHub / eden-emu.dev, never anything about your device.
- The scan script is pushed to `/data/local/tmp`, run, and deleted.
- Markdown exports leave out the serial number.
- Backups stay in the folder you choose. Game files, BIOS and emulator settings aren't included
  (RetroArch's config holds your RetroAchievements token, so it's deliberately left out).

## 13. Troubleshooting

| Problem | Fix |
|---|---|
| Red banner *server not reachable* / Firefox "NetworkError when attempting to fetch resource" | The Python server stopped (its terminal was closed, or it was launched from a tool that ends the process after a while). Run `python3 thor_analyzer.py` in a terminal you keep open; the page reconnects by itself |
| Device shows **unauthorized** | Unlock the Thor and accept the USB debugging prompt |
| **offline** | Unplug/replug, or `adb kill-server` then retry |
| Wi-Fi pairing fails | Code expired (dialog closed), wrong port (pairing ≠ connect), or guest Wi-Fi/client isolation |
| Firmware shows "Unknown" | Your build stores the version in an unrecognised property; check **Settings › System › Thor OTA**. Send us the `Advanced › Properties` row containing the version! |
| Port 8642 busy | `python3 thor_analyzer.py --port 8643` |
