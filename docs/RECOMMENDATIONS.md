# AYN Thor – recommended configuration (research notes)

This is the research behind the checks in Thor Analyzer. It was compiled on
**2026-10-15** and re-reviewed on **2026-10-16** against forums, emulator release notes and
source code (details and the per-topic reasoning: [BEST_PRACTICES_REVIEW.md](BEST_PRACTICES_REVIEW.md)). When the community consensus
changes, update `thoranalyzer/catalog.py` (data) and `thoranalyzer/rules.py`
(checks) — and this file.

Confidence legend: **✔ consensus** (several guides agree) · **◐ single source** · **⚠ inferred** (not verified on a Thor).

---

## 1. Know your hardware

| Variant | SoC | RAM / storage | Notes |
|---|---|---|---|
| Lite | Snapdragon 865 (SM8250, Adreno 650) | 8 GB / 128 GB | Lighter RetroArch cores; be conservative with Switch, Wii U, PC |
| Base | Snapdragon 8 Gen 2 (SM8550, Adreno 740) | 8 GB / 128 GB | Everything below applies |
| Pro | Snapdragon 8 Gen 2 | 12 GB / 256 GB | |
| Max | Snapdragon 8 Gen 2 | 16 GB / 512 GB or 1 TB | |

Common: 6" AMOLED 1920×1080 120 Hz top screen, 3.92" OLED 1240×1080 60 Hz
bottom screen, 6000 mAh, Wi-Fi 7, BT 5.3, USB-C video out, microSD.
Ships with **Android 13**. Linux (ROCKNIX) is also possible. ✔

**How the app detects it:** `ro.soc.model` / `ro.board.platform` (`kalama` = 8 Gen 2)
+ `MemTotal` rounded to the marketing tier. A real Thor reports **`QCS8550`** (Qualcomm's
embedded SKU of the 8 Gen 2), product/device `kalama`, and `ro.vendor.retro.name=Q9`. ✔ verified

## 2. Firmware

- Keep the Thor OTA up to date: **Settings › System › Thor OTA › Check Version**. ✔
- The version is in **`ro.fota.version`** (e.g. `1.0.0.377`), and the build date is in
  `ro.build.display.id` (`Thor_V1.0.0.377_20260206_165408_user`). ✔ verified on a real unit
- Latest version in the community changelog: **v1.0.0.377 (2026-02-08)**. ◐
  The changelog had nothing newer at research time, so your console's updater is the source of truth.
- Why it matters: v1.0.0.360 added custom fan curves, a more aggressive Smart fan in
  High performance mode, OLED anti-burn-in, an 80% charge limit and Wi-Fi freeze fixes.
  v1.0.0.372 added an OLED "Ultra Black" mode and fixed the 1% battery-gauge bug. ◐
- Power-cycle after an OTA (the battery % can reset). ◐

## 3. Performance & thermals

| Setting | Recommendation | Confidence |
|---|---|---|
| Performance mode | **Standard globally**, and **High as a per-app profile** (floating-icon swipe) on PS2, GameCube and Switch emulators. High only raises the GPU floor (measured), so leaving it on globally just costs battery. | ✔ |
| Fan | **Smart with an edited curve** (firmware ≥ .360); Sport for the heaviest games. 70–80 °C under load is normal; in the 90s, steepen the curve. | ✔ |
| Fan curve reference | GPU temperature rather than CPU (the console ships on CPU) | ◐ |
| Refresh rate | **60 Hz for DS/3DS/Wii U** (the bottom screen tears at 120 Hz) and 3D games (60 fps anyway); 120 Hz for the UI and 2D | ✔ |
| GPU drivers | For Switch, 3DS and PS2 emulators, install the **Turnip** driver the emulator recommends (Eden: GPU Driver Manager › Fetch). Some games prefer the stock Qualcomm driver, so pick per game. | ✔ |

Vendor settings keys (Settings.System), taken from **OdinTools** for the Odin 2 ⚠:
`performance_mode` (0 Standard, 1 Performance, 2 High), `fan_mode` (0 Off, 1 Quiet,
4 Smart, 5 Sport), `trigger_input_mode` (0 Analog, 1 Digital, 2 Both),
`flip_button_layout` (1 = Xbox), `charging_limit_greater_than_80`, `is_charging_separation`.
**Verified on a real Thor (fw 1.0.0.377):** `performance_mode`, `fan_mode`, `flip_button_layout`,
`no_create_gamepad_button_layout`, `is_charging_separation` exist, plus Thor-specific
`fan_thermal_management_area=CPU` and `is_quick_set_performance_and_fan_enable`.
`trigger_input_mode` and `charging_limit_greater_than_80` were *not* present (they may only appear
once changed). The value meanings are still Odin-derived, so they stay "inferred" and are never written.
Both panels expose **60 and 120 Hz** modes (including the 3.92" bottom screen). The cap is the
stock `peak_refresh_rate` setting.

**Confirmed by the user and measured on hardware (2026-10-15):** `performance_mode` 0/1/2 = Standard/Performance/High
(High raises the GPU minimum clock 401 → 615 MHz; maximum clocks are unchanged). `fan_mode` 1/4/5 = Quiet/Smart/Sport
(Smart ≈ 4500 RPM, Sport ≈ 8700 RPM at idle). The fan is readable at `/sys/class/gpio5_pwm2/{speed,duty,period}`.
Both are writable from `adb shell settings put system …` and take effect immediately.
The **80% charge limit** is `percent_80_charge_limit` (0/1). It's created the first time you toggle the limit,
mirrored by `/sys/class/qcom-battery/limit_capacity_charge`, and also writable from adb (verified).

### Emulator settings checked by the app (B-04)

| Emulator | Setting | Recommended | Source |
|---|---|---|---|
| RetroArch | Video driver | Vulkan (then update Slang shaders) | Junub |
| RetroArch | Hotkeys | Select = hotkey enable; Start quit, X menu, R1/L1 save/load state, R2 fast-forward | Junub |
| RetroArch | Saving | Auto save + auto load state on, Confirm Quit off (hardcore achievements disable states) | Junub |
| RetroArch | System/BIOS directory | `roms/bios` | Junub |
| RetroArch | SaveRAM autosave interval | > 0 (Android default 10 s); 0 loses in-game saves on a crash | RetroArch `config.def.h` |
| Dolphin | Backend / resolution / shaders | Vulkan, 2–3×, **Hybrid ubershaders** (`ShaderCompilationMode = 2`; 1 is *Exclusive*, smooth but GPU-heavy) | Junub + Dolphin source + forum |
| Dolphin | General | Change discs automatically, fallback region NTSC-U | Junub |
| ARMSX2 / NetherSX2 | Upscale | 2.5× (≈1080p) | Junub |
| Azahar *(not audited yet)* | Graphics / layout | Vulkan, async shaders on, 3–4×, disable right-eye render, V-Sync off; Landscape → Single Screen, Secondary → Bottom Screen | RGC + Junub |

### GameNative (PC / Steam) – recommended setup

Shown in the app as an info card while GameNative is installed. The container settings aren't audited yet (B-34).

| Where | Setting | Recommended | Source |
|---|---|---|---|
| Settings → Modify Default Config | when | **before** installing games (it only applies to games installed afterwards) | Joey |
| Graphics | Driver | default Wrapper + Turnip 26.0.0 (R6 and R8 tested on the Thor's Adreno 740); change per game only | Joey + AoE-Thor |
| Graphics | DX wrapper | DXVK for DX9–11, **VKD3D** for DX12 | AoE-Thor |
| Emulation | 64-bit emulator | **FEXCore Intermediate** (Stability is very slow; Box64 was much slower in Thor tests) | AoE-Thor |
| General / Graphics | Resolution | 720p + Sharpness Boost **CAS**; 1080p only for light games | Joey |
| Environment | `DXVK_FRAME_RATE` | 60 (30 for heavy games) | Joey |
| AYN per-game profile | Gamepad / perf / fan | Xbox style, High, Smart or Sport | Joey |
| Display | Refresh rate | 120 Hz, set before launching | AoE-Thor |
| Downloads & Storage | Speed / location | default speed (Blazing heats the device), internal storage | Joey |
| Troubleshooting | | EmuReady (GameNative filter), then Edit container per game (e.g. Unpack files) | Joey |

## 4. Android settings (from the guides)

| Setting | Recommended | Auto-fix in app |
|---|---|---|
| Developer options | On (tap Build number 7×) | — (needed to connect) |
| Window / transition / animator scale | **0.5×** | ✅ |
| Screen timeout | **30 min** (one minute cuts cutscenes) | ✅ |
| Do Not Disturb | On ("it's a console, not a phone") | manual |
| Screen lock | None for couch use. Keep a PIN if accounts are on it. | manual, info only |
| Controller style | Standard = Nintendo layout. Streaming apps expect Xbox. Always re-check A/B/X/Y after auto-mapping. | info |
| 80% charge limit | On if the Thor mostly lives on a charger. Charge separation (bypass) is for docked play; enable it *before* launching a game. | info |
| Wireless debugging | Turn off when you're done | info |

## 5. Apps

**Install path:** [Obtainium](https://github.com/ImranR98/Obtainium) + the **dual-screen** JSON from the
[RJNY Obtainium Emulation Pack](https://github.com/RJNY/Obtainium-Emulation-Pack) (v8.0.1 at research time).
Add a GitHub fine-grained token in Obtainium so you don't hit the rate limit. ✔

| System | Recommended (package id) | Alternatives | Avoid (outdated) |
|---|---|---|---|
| Retro (NES → PS1-era, arcade, N64, DC) | RetroArch AArch64 (`com.retroarch.aarch64`) | Play Store RetroArch | RetroArch 32-bit |
| DS | **WatermelonDS** (`me.magnum.melondualds`) | melonDS | DraStic (unmaintained) |
| 3DS | **Azahar** (`org.azahar_emu.azahar`) **≥ 2126.2** (security fix). Set Landscape → Single Screen, Secondary → Bottom Screen | Citra MMJ (`org.citra.emu`); AzaharPlus (owners use it for Cocoon dual-screen; the Azahar devs warn about forks) | Citra, Lime3DS, Mandarine |
| PS1 | RetroArch (SwanStation/Beetle PSX HW) or DuckStation (**frozen**: no Android build since May 2025) | | ePSXe |
| PS2 | **ARMSX2** (`com.armsx2`, open source, monthly releases, RA hardcore) | NetherSX2 patch (`xyz.aethersx2.android`, last release Dec 2025) per game; NetherSX2-Turnip (Cocoon doesn't detect it) | original AetherSX2 build |
| PSP | PPSSPP | | |
| GameCube / Wii | Dolphin (`org.dolphinemu.dolphinemu`) | | Dolphin MMJR |
| Wii U | Cemu dual-screen (`info.cemu.cemu`), experimental | | |
| Switch | **Eden** (`dev.eden.eden_emulator`, standard build) | Citron Neo (no release since Apr 2026) | yuzu, Sudachi, suyu, Strato, Skyline |
| Dreamcast | Flycast | RetroArch | |
| PC (Windows) | **GameNative** (`app.gamenative`, standard APK) for Steam games | Winlator (desktop, non-Steam games), Winlator-Ludashi, GameHub Lite (fastest, closed-source base, quiet since Jul 2026) | Winlator CMOD (no release since Dec 2025) |

Frontends: **Cocoon** (free, built for dual screen; the default pick), **ES-DE** (paid, great
for huge libraries), iiSU (alpha, 3DS-style), Daijishō (single-screen), Console Launcher. Set
the frontend as the Home app. ✔
File managers: Solid Explorer (paid) or MiXplorer (free) + ZArchiver. ✔
Streaming: **Artemis** (with Apollo on the PC) or Moonlight (with Sunshine). ✔
Nice-to-haves: Syncthing-Fork (save sync), CHDroid, Bifrost (LED control), Mjolnir +
Jarngreipr, DS Keyboard, Pixel Guide.

## 6. Game library

- Use the **ES-DE folder layout** ([template](https://github.com/retrogamecorps/ES-DE-Directories)),
  ideally on an exFAT microSD. Note `nds` = DS and `n3ds` = 3DS. ✔
- 3DS: encrypted dumps won't boot. Decrypted `.3ds` works again since **Azahar 2124.3** (2026-01-29), so renaming to
  `.cci` is no longer needed. Azahar 2123+ can compress to `.zcci` / `.zcia`. ✔
- DS: zip `.nds` files; melonDS/WatermelonDS read them directly. ◐
- Disc systems: convert to **CHD** (PS1, PS2, Dreamcast, Saturn, Sega CD) and **RVZ** for GameCube/Wii (Dolphin › Convert File). ✔
- BIOS in `roms/bios`; point RetroArch's System/BIOS directory there. Switch needs
  `prod.keys` plus matching firmware. ✔

## 7. Common problems (quick fixes)

| Symptom | Fix |
|---|---|
| Obtainium download stalls | Missing GitHub token or rate limit |
| 3DS: both screens squashed on top | Azahar: Landscape → Single Screen, Secondary → Bottom Screen |
| 3DS game doesn't appear or boot | Encrypted dump, or Azahar older than 2124.3 |
| Bottom screen tears | You're at 120 Hz; switch to 60 Hz |
| Dolphin "failed to submit command buffer" | Switch that game to the other graphics backend |
| Switch: black shimmer | Install the recommended Turnip driver |
| Frontend launches a black screen | Wrong emulator/core assigned to that system |

## Sources

- Junub Games – [AYN Thor Full Setup Guide](https://junubgames.com/ayn-thor-setup-guide/) (most detailed, 2026)
- Retro Handhelds – [AYN Thor Setup Guide](https://retrohandhelds.gg/ayn-thor-setup-guide/)
- Retro Game Corps – [Dual-Screen Android Handheld Guide](https://retrogamecorps.com/2025/10/27/dual-screen-android-handheld-guide/) (updated 2026-04-03)
- Joey's Retro Handhelds – [AYN Thor Setup Guide](https://www.joeysretrohandhelds.com/guides/ayn-thor-setup-guide/)
- [Community AYN Thor OTA changelog](https://github.com/ChimeraGaming/AYN-OTA-Changelogs/blob/main/Thor.md)
- [RJNY Obtainium Emulation Pack](https://github.com/RJNY/Obtainium-Emulation-Pack) (package ids)
- [OdinTools](https://github.com/langerhans/OdinTools) (AYN vendor settings keys, Odin 2)
- [postmarketOS wiki – AYN Thor](https://wiki.postmarketos.org/wiki/AYN_Thor_(ayn-thor)) (Android 13, SM8550)
- Added 2026-10-16: [Azahar 2124.3](https://github.com/azahar-emu/azahar/releases/tag/2124.3),
  [Azahar advisory GHSA-h74v-5mw8-qg8r](https://github.com/azahar-emu/azahar/security/advisories/GHSA-h74v-5mw8-qg8r),
  [Dolphin `VideoConfig.h`](https://github.com/dolphin-emu/dolphin/blob/master/Source/Core/VideoCommon/VideoConfig.h),
  [RetroArch `config.def.h`](https://github.com/libretro/RetroArch/blob/master/config.def.h),
  [ElOtroLado Thor thread](https://www.elotrolado.net/hilo_ayn-thor-estilo-3ds-dual-screen-android_2522720),
  [Retro Handhelds on DuckStation Android](https://retrohandhelds.gg/duckstation-on-android-is-basically-on-life-support-now/).
  Full list in [BEST_PRACTICES_REVIEW.md](BEST_PRACTICES_REVIEW.md).
- Added 2026-10-21 (PC tiers): [DROIX comparison](https://droix.net/blogs/gamenative-vs-gamehub-vs-winlator/),
  [Retro Handhelds on GameNative 1.0](https://retrohandhelds.gg/gamenative-finally-reaches-1-0-pre-release/),
  [Notebookcheck on GameNative](https://www.notebookcheck.net/GameNative-promises-hassle-free-Windows-game-emulation-on-Android.1039653.0.html),
  and the GitHub releases of each project (activity checked that day). The comparisons test Snapdragon 8 Elite
  devices, not the Thor's 8 Gen 2.
- Added 2026-10-21 (GameNative setup): [Joey's GameNative Setup Guide](https://www.joeysretrohandhelds.com/guides/gamenative-setup-guide/),
  [Age of Empires on the AYN Thor with GameNative](https://github.com/tarikbc/aoe4-gamenative) (container values measured on a Thor).
