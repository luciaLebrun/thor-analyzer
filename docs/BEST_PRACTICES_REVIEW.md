# Best-practices review: 2026-10-16

This is a second look at every recommendation Thor Analyzer makes (`catalog.py`, `rules.py`, `emuconfig.py`,
`docs/RECOMMENDATIONS.md`). The 2026-10-15 research leaned mostly on one guide (Junub). This pass checks each claim
against **different kinds of sources**: community forums, official emulator release notes, emulator **source code**,
live GitHub release feeds, news coverage, and guides in three languages. Where sources disagree, the measurements
taken on your Thor on 2026-10-15 decide.

Nothing in the code has changed yet. The proposed changes are at the bottom, with an empty *Decision* column.

---

## 1. Sources and how much each one counts

| Source | Kind | Lang. | Date | Weight | Notes |
|---|---|---|---|---|---|
| Azahar GitHub release notes (2123, 2124.3) | official | EN | 2025-08 / 2026-01 | ★★★ | Primary source for 3DS formats |
| Dolphin source `VideoConfig.h`, `GraphicsSettings.cpp` | source code | — | master | ★★★ | Ground truth for `GFX.ini` values |
| RetroArch source `config.def.h` | source code | — | master | ★★★ | Ground truth for Android defaults |
| GitHub release feeds (16 projects, fetched today) | live data | — | 2026-10-16 | ★★★ | Who is still maintained |
| **Your Thor, measured over adb** | device | — | 2026-10-15 | ★★★ | Beats any guide when they conflict |
| [ElOtroLado AYN Thor thread](https://www.elotrolado.net/hilo_ayn-thor-estilo-3ds-dual-screen-android_2522720) (1,160+ replies, pages 19–24) | forum | ES | Apr–Oct 2026 | ★★ | Real owners, recent; anecdotal |
| [Dolphin forums: Exclusive vs Hybrid ubershaders](https://forums.dolphin-emu.org/Thread-exclusive-vs-hybrid-ubershaders) | forum | EN | — | ★★ | Answer from Dolphin regulars |
| [libretro/RetroArch #4901](https://github.com/libretro/RetroArch/issues/4901) (SRAM autosave) | issue tracker | EN | 2017–2019 | ★★ | Background for the autosave check |
| [Junub Games: AYN Thor setup guide](https://junubgames.com/ayn-thor-setup-guide/) | guide | EN | 2026-10 | ★★ | Most detailed, but one person's setup |
| [Retro Game Corps: dual-screen guide](https://retrogamecorps.com/2025/10/27/dual-screen-android-handheld-guide/) | guide | EN | 2026-04-03 | ★★ | Independent of Junub; best Azahar section |
| [Retro Handhelds: Thor setup guide](https://retrohandhelds.gg/ayn-thor-setup-guide/) + news | guide/news | EN | 2026 | ★★ | Draws on fan curves from its Discord |
| [Joey's Retro Handhelds](https://www.joeysretrohandhelds.com/guides/ayn-thor-setup-guide/) | guide | EN | 2026 | ★★ | |
| [Retro Handhelds: "DuckStation on Android is on life support"](https://retrohandhelds.gg/duckstation-on-android-is-basically-on-life-support-now/), [Android Authority](https://www.androidauthority.com/duckstation-ends-android-support-3648430/) | news | EN | 2026-03 | ★★ | Two outlets reporting the same developer statement |
| [ayn-thor.fr: configuration](https://ayn-thor.fr/ayn-thor-configuration) | fan blog | FR | 2026-09 | ★ | **Weighted down:** its performance-profile names ("économie / équilibré / performance") don't match the firmware (Standard / Performance / High) |
| [Held Games](https://heldgames.com/guides/eden-vs-kenji-nx-vs-citron) (Dolphin and Switch guides) | affiliate blog | EN | 2026-05 | ★ | Used only to back up stronger sources |

**Gap:** Reddit (r/AYNThor, r/SBCGaming, r/EmulationOnAndroid) blocks my search and fetch tools, so I couldn't
read those threads. The forum coverage comes from ElOtroLado (Spanish) and the Dolphin and libretro trackers instead.
Discord-only knowledge only reaches this review where a guide quotes it (for example, Retro Handhelds' fan curve).

---

## 2. Verdicts, topic by topic

Legend: ✅ keep · ✏️ reword or retune · ❌ wrong, fix · ➕ new check

### Firmware
- ✅ **v1.0.0.377 is still the latest known build.** The community changelog has nothing newer. One site cites
  "THOR_8G2.V2.4.1_20260901", which doesn't match AYN's numbering and appears nowhere else, so I ignored it.

### Performance and thermals
- ✏️ **Performance mode.** Every source agrees: Standard for 2D/retro, higher modes for PS2, GameCube and Switch.
  Two things change the advice:
  1. Your own measurement shows High only raises the **GPU floor** (401 → 615 MHz); the maximum clocks are the same.
     It reduces ramp-up stutter but doesn't unlock extra performance.
  2. The floating-icon swipe gives **per-app profiles** (performance, fan, controller style), according to Junub.
     So the right advice is "global Standard, High as a per-app profile on PS2, GC and Switch emulators", not
     "switch it by hand before each game".
- ✏️ **Fan.** The consensus is Smart with an **edited curve** (Junub, Retro Handhelds, YouTube). Sport is the brute-force option.
  - ➕ Junub says to set the curve's reference to **GPU** temperature. Retro Handhelds confirms the CPU/GPU choice
    exists. Your Thor reports `fan_thermal_management_area=CPU`. This is ◐ single-source, so it should be an
    info-level hint, not a warning. The meaning of the key's values needs a reversible toggle test first.
  - ✏️ Temperatures: "70–80 °C under load is normal; in the 90s, make the curve steeper" (Junub). This replaces the
    current "keeps the SoC under ~70 °C", which reads as if 75 °C were a problem.
- ✏️ **Refresh rate.** The sources conflict, and your device settles it:
  - Junub says "only the top panel does 120 Hz", but your Thor exposes 60 and 120 Hz on **both** panels (measured).
  - Junub and ElOtroLado users report **bottom-screen tearing at 120 Hz in DS and 3DS games**. ayn-thor.fr adds that
    60 fps emulators gain nothing from 120 Hz and cost battery.
  - → New advice: **60 Hz while using dual-screen emulators** (DS, 3DS, Wii U); 120 Hz for the UI and 2D. When a
    DS or 3DS emulator is installed and the cap is 120 Hz, the finding should say so explicitly. It stays *info*,
    because it's a trade-off.
- ✅ **GPU drivers.** The stock Qualcomm driver is the baseline and Turnip is a per-game fix. Junub needed Turnip in Eden
  (black shimmer). RGC found that custom drivers give **no benefit in Azahar** on the Thor. No source has
  740-specific Turnip guidance, so per-game remains the right wording.

### Android settings
- ✅ Animations at 0.5×, 30-minute timeout, Do Not Disturb and no lock screen. Low stakes, and no source disagrees.
- ✅ Charge separation: **turn it on before launching a game** (Junub: toggling it mid-game crashed the console).
- ✅ 80% charge limit: universal advice, and ElOtroLado owners enable it on day one.
- ➕ **OLED Ultra Black on** and **pixel-shift interval of about 300 s** (Junub). These are good candidates for checks, but
  their settings keys are unknown. Find them with the B-01 settings-diff method first.

### Apps and emulators

| System | Current verdict in the app | New verdict | Evidence |
|---|---|---|---|
| PS1 | DuckStation **recommended** | ❌ → **good, frozen**. Still the best-running app, but archive the APK; RetroArch SwanStation/Beetle PSX are the hedge | No Android build since 2025-05-01; in March 2026 Stenzek said there will be no more Android updates; GitHub releases ship **no APK** |
| PS2 | NetherSX2 **and** ARMSX2 both "recommended" | ✏️ **ARMSX2 first**, NetherSX2 as the compatibility fallback | ARMSX2 2.8.3 (2026-10-11), monthly releases, open source, RetroAchievements hardcore. NetherSX2 patch 2.2n is dated **2025-12-25**. Junub still defaults to NetherSX2, Android Authority now leans ARMSX2. Cocoon doesn't detect NetherSX2-Turnip (ElOtroLado, Apr 2026) |
| 3DS | Azahar recommended, Citra MMJ fallback | ✅ keep. ➕ add **AzaharPlus** as a *fallback* | ElOtroLado owners use AzaharPlus + Citra MMJ for dual-screen launches from Cocoon (Sep 2026). But the Azahar devs call such forks "dubiously safe", and AzaharPlus's original reason to exist (.3ds support) is gone |
| DS | WatermelonDS recommended | ✅ keep | Junub and Joey: WatermelonDS. RGC: melonDS (written before WatermelonDS took off). WatermelonDS 0.8.0.rc2 (2026-09-25), active |
| Switch | Eden recommended, Citron Neo good | ✅ Eden. ✏️ Citron Neo note: "no release since 2026-04-27" | Every comparison names Eden as the 8 Gen 2 default. Kenji-NX targets the 8 Elite, so don't add it |
| GC/Wii | Dolphin | ✅ | Dolphin **2609** is out (you have 2606) |
| Retro | RetroArch AArch64 recommended, universal "good" | ✅ keep | Junub, and ElOtroLado: "don't take it from the Play Store, use the buildbot". RetroArch 1.22.2 is still the latest stable |
| Frontend | Cocoon default, ES-DE, iiSU | ✅ keep, ✏️ note the trade-off | ElOtroLado is split: "Cocoon essential on this console" vs "too green; overlays the bottom screen when you return to the menu". ES-DE for large libraries |
| Obtainium pack | v8.0.1 | ✅ | v8.0.1 published 2026-10-15 |

### Emulator settings (B-04)
- ❌ **Dolphin shader compilation.** In Dolphin's source, `ShaderCompilationMode` is
  `0 Synchronous, 1 SynchronousUberShaders, 2 AsynchronousUberShaders, 3 AsynchronousSkipRendering`.
  The UI calls these *Specialized, **Exclusive** ubershaders, **Hybrid** ubershaders, Skip drawing*. The app labels 1 as
  "Synchronous ubershaders" and **passes** it. Exclusive mode is the GPU-heavy one, though: on the Dolphin forum,
  "you're only running Ubershaders during the times when shaders are compiling" describes Hybrid, while Exclusive
  runs them all the time. Fix: 2 = pass, 1 = info ("smooth but heavy; drop it if 2–3× stutters"),
  3 = info (pop-in), 0 = warn.
- ✅ Dolphin: Vulkan, 2–3×, auto disc change and NTSC-U fallback. Held Games adds "3× for lighter games only".
- ➕ **RetroArch `autosave_interval`.** On Android, RetroArch defaults to flushing SRAM every **10 s** (`config.def.h`).
  If someone sets it to 0, in-game saves are only written on a clean exit, which leads to the "GBA progress lost"
  complaints. Warn when it's `0`. The key is already in `retroarch.cfg` and holds no secrets.
- ✅ RetroArch hotkeys, Vulkan, BIOS folder. ✏️ Auto save/load state: keep it at *low* severity. Junub's own advice is
  "save in-game *and* make a state a habit". One muOS report shows the auto-state occasionally failing on first load, so
  it's a safety net, not a substitute.
- ✅ ARMSX2 2.5× upscaling (Junub, NetherSX2 wizard). Your ARMSX2 is **2.6.1 vs 2.8.3**, which the update checker
  should already flag.
- ➕ Azahar targets for B-04 phase 2 (RGC and Junub agree): Vulkan, **async shader compilation on**, internal resolution
  3–4×, **Disable right-eye render on**, **V-Sync off** (lower input lag), Landscape → **Single Screen**,
  Secondary display → **Bottom Screen**.

### Game library
- ❌ **3DS `.3ds` warning is obsolete.** Azahar **2124.3 (2026-01-29)** restored `.3ds`. Only *encrypted* dumps
  still fail. Junub's troubleshooting table still says "rename to .cci", so that guide is stale here.
  → Drop the warning. Instead, add an info line: "encrypted dumps won't boot; Azahar 2123+ can compress to
  `.zcci` / `.zcia` (Z3DS)".
- ✏️ **ROMs on microSD vs internal.** Junub and RGC say microSD (exFAT). ayn-thor.fr points out that internal UFS is much
  faster for PS2, GC and Switch, and another guide warns that PC emulation from microSD can crash. → Reword the info
  finding: "retro/DS/PSP on the card is ideal; keeping PS2, GC, Switch and PC on internal storage is fine and faster".
  On your Thor (256 GB, no card) this stays *info*.
- ✅ CHD, RVZ, zipped `.nds` (RGC also recommends `.wua` for Wii U).

---

## 3. Bugs found during the review

1. **Update checker gives a false "update available" for DuckStation.** `UPDATE_SOURCES` points
   `com.github.stenzek.duckstation` at `stenzek/duckstation`. That repo's rolling `latest`/`preview` releases are
   desktop-only (no APK), and the date fallback in `updates.py` compares them with the Android install date. Any
   sideloaded DuckStation will always look out of date.
2. **Dolphin shader-mode label and verdict** (see above).
3. **`n3ds_format` warning** contradicts the current Azahar (see above), and it costs you score points for nothing.

---

## 4. Changes, and what was implemented (2026-10-16)

Found while implementing: **Azahar security advisory
[GHSA-h74v-5mw8-qg8r](https://github.com/azahar-emu/azahar/security/advisories/GHSA-h74v-5mw8-qg8r)** (high, published
2026-10-08). Every stable Azahar from 2120 through 2126.1.2 lets a malicious 3DS file run code in the host process;
2126.2 fixes it. This adds R-14.

| # | Change | Status |
|---|---|---|
| R-1 | Dolphin shader mode: correct labels, Hybrid = pass, Exclusive / Skip drawing = info, Specialized = warn | ✅ done (`emuconfig.py`) |
| R-2 | `.3ds` warning dropped. Info about encrypted dumps and `.zcci`; **warn only when Azahar is older than 2124.3** | ✅ done (`rules.py`) |
| R-3 | DuckStation → *good* with a "frozen" note. Update checker shows **No longer updated** instead of a false "update" | ✅ done (`catalog.py`, `updates.py`, `app.js`) |
| R-4 | PS2: ARMSX2 is the only *recommended*; NetherSX2 and NetherSX2-Turnip → *good* with notes. Coverage findings now explain why the recommended app wins | ✅ done |
| R-5 | Refresh-rate finding: 60 Hz for DS/3DS/Wii U, and names your installed dual-screen emulators | ✅ done |
| R-6 | Fan (70–80 °C normal) and performance-mode (per-app profiles, High = GPU floor only) wording | ✅ done |
| R-7 | RetroArch `autosave_interval` check (warn on 0) | ✅ done |
| R-8 | AzaharPlus catalog entry | ⏸ deferred. Its "replace" build reuses `org.azahar_emu.azahar`, so it can't be told apart by package id; mentioned in Azahar's note instead → BACKLOG B-26 |
| R-9 | Citron Neo note "no release since April 2026" | ✅ done |
| R-10 | Fan curve reference hint (CPU vs GPU) | ✅ read-only info finding, marked *inferred*. Verifying the value meanings on the device → BACKLOG B-27 |
| R-11 | OLED Ultra Black / pixel-shift checks | ⏸ needs settings-key discovery on the device → BACKLOG B-28 |
| R-12 | `RECOMMENDATIONS.md` brought in line | ✅ done |
| R-13 | Azahar targets for B-04 phase 2 | ✅ added to BACKLOG B-04 |
| R-14 | **New:** known security fixes per app (`catalog.MIN_VERSIONS`); first entry Azahar < 2126.2 → high-severity warning | ✅ done |

**Effect on your Thor:** Azahar wasn't installed on 2026-10-15, so R-14 only matters if you add it (install ≥ 2126.2).
R-2 only matters once you have `.3ds` files. R-5 adds a 60 Hz hint because you have melonDS. ARMSX2 2.6.1 → 2.8.3
and Dolphin 2606 → 2609 show up in the update checker. Fan on Quiet stays *info*, because that was your choice.
