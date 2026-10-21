"""Reference knowledge about the AYN Thor and its software ecosystem.

This is the file to edit when the community consensus changes (a new
emulator fork wins, a new firmware ships...). Every entry is plain data.
Research notes and sources: docs/RECOMMENDATIONS.md.
"""

SOURCES = {
    "junub": ("Junub Games – AYN Thor Full Setup Guide", "https://junubgames.com/ayn-thor-setup-guide/"),
    "rh": ("Retro Handhelds – AYN Thor Setup Guide", "https://retrohandhelds.gg/ayn-thor-setup-guide/"),
    "rgc": ("Retro Game Corps – Dual-Screen Android Handheld Guide", "https://retrogamecorps.com/2025/10/27/dual-screen-android-handheld-guide/"),
    "joey": ("Joey's Retro Handhelds – AYN Thor Setup Guide", "https://www.joeysretrohandhelds.com/guides/ayn-thor-setup-guide/"),
    "ota": ("Community AYN Thor OTA changelog", "https://github.com/ChimeraGaming/AYN-OTA-Changelogs/blob/main/Thor.md"),
    "pack": ("RJNY Obtainium Emulation Pack", "https://github.com/RJNY/Obtainium-Emulation-Pack"),
    "odintools": ("OdinTools (AYN Odin 2 settings keys)", "https://github.com/langerhans/OdinTools"),
    "esde_dirs": ("Retro Game Corps ES-DE directory template", "https://github.com/retrogamecorps/ES-DE-Directories"),
    "pmos": ("postmarketOS wiki – AYN Thor", "https://wiki.postmarketos.org/wiki/AYN_Thor_(ayn-thor)"),
    # Added by the 2026-10-16 best-practices review (docs/BEST_PRACTICES_REVIEW.md).
    "azahar_3ds": ("Azahar 2124.3 release notes (.3ds support restored)", "https://github.com/azahar-emu/azahar/releases/tag/2124.3"),
    "azahar_sec": ("Azahar security advisory GHSA-h74v-5mw8-qg8r", "https://github.com/azahar-emu/azahar/security/advisories/GHSA-h74v-5mw8-qg8r"),
    "dolphin_src": ("Dolphin source – ShaderCompilationMode", "https://github.com/dolphin-emu/dolphin/blob/master/Source/Core/VideoCommon/VideoConfig.h"),
    "ra_src": ("RetroArch source – Android defaults (config.def.h)", "https://github.com/libretro/RetroArch/blob/master/config.def.h"),
    "duck_news": ("Retro Handhelds – DuckStation on Android is on life support", "https://retrohandhelds.gg/duckstation-on-android-is-basically-on-life-support-now/"),
    "eol": ("ElOtroLado – AYN Thor owners' thread", "https://www.elotrolado.net/hilo_ayn-thor-estilo-3ds-dual-screen-android_2522720"),
    "esde_systems": ("ES-DE system list for Android (accepted formats)", "https://gitlab.com/es-de/emulationstation-de/-/blob/master/resources/systems/android/es_systems.xml"),
    "esde_guide": ("ES-DE user guide", "https://gitlab.com/es-de/emulationstation-de/-/blob/master/USERGUIDE.md"),
    # Added 2026-10-21 for the GameNative setup guide (backlog B-34).
    "joey_gn": ("Joey's Retro Handhelds – GameNative Setup Guide", "https://www.joeysretrohandhelds.com/guides/gamenative-setup-guide/"),
    "aoe_thor": ("Age of Empires IV on the AYN Thor with GameNative (container notes)", "https://github.com/tarikbc/aoe4-gamenative"),
}

# Latest firmware we know about. The community changelog was last updated for
# v1.0.0.377 (2026-02-08); the device's own updater is the source of truth.
LATEST_FIRMWARE = {"version": "1.0.0.377", "date": "2026-02-08", "source": "ota"}

VARIANTS = {
    "Lite": {"soc": "Snapdragon 865", "ram": 8, "storage": "128 GB"},
    "Base": {"soc": "Snapdragon 8 Gen 2", "ram": 8, "storage": "128 GB"},
    "Pro": {"soc": "Snapdragon 8 Gen 2", "ram": 12, "storage": "256 GB"},
    "Max": {"soc": "Snapdragon 8 Gen 2", "ram": 16, "storage": "512 GB / 1 TB"},
}

REFERENCE_SPECS = {
    "top_screen": "6\" AMOLED 1920×1080, 120 Hz",
    "bottom_screen": "3.92\" OLED 1240×1080, 60 Hz",
    "gpu": "Adreno 740 (8 Gen 2) / Adreno 650 (Lite)",
    "battery": "6000 mAh",
    "wireless": "Wi-Fi 7, Bluetooth 5.3",
    "os": "Android 13",
}

# Vendor settings keys. Names come from OdinTools (AYN Odin 2). On a real Thor
# (fw 1.0.0.377) performance_mode, fan_mode, flip_button_layout,
# no_create_gamepad_button_layout and is_charging_separation exist; the value
# meanings are still Odin-derived, so the UI labels them "inferred".
VENDOR_KEYS = {
    "performance_mode": {"ns": "system", "label": "Performance mode", "verified": True,
                         "values": {"0": "Standard", "1": "Performance (Medium)", "2": "High performance"}},
    "fan_mode": {"ns": "system", "label": "Fan mode", "verified": True,
                 "values": {"0": "Off", "1": "Quiet", "4": "Smart", "5": "Sport"}},
    "trigger_input_mode": {"ns": "system", "label": "L2/R2 mode",
                           "values": {"0": "Analog", "1": "Digital", "2": "Both"}},
    "flip_button_layout": {"ns": "system", "label": "Controller style (flipped = Xbox)", "verified": True,
                           "values": {"0": "Standard (Nintendo)", "1": "Xbox"}},
    "no_create_gamepad_button_layout": {"ns": "system", "label": "Controller disabled",
                                        "values": {"0": "No", "1": "Yes (Ban on use)"}},
    # Verified 2026-10-16 (B-27): switching the reference in Fan → Smart → Edit flips this key CPU ⇄ GPU,
    # and a value written over adb shows up in AYN's editor. Saving that editor also sets fan_mode to Smart.
    "fan_thermal_management_area": {"ns": "system", "label": "Fan curve reference sensor", "verified": True,
                                    "values": {"CPU": "CPU", "GPU": "GPU"}},
    "is_quick_set_performance_and_fan_enable": {"ns": "system", "label": "Quick performance/fan tiles", "values": {"0": "Off", "1": "On"}},
    "end_button_behavior": {"ns": "system", "label": "Power button behaviour", "values": {}},
    # Thor key, found 2026-10-15 by diffing settings before/after enabling the limit on the console.
    # Mirrored by the kernel at /sys/class/qcom-battery/limit_capacity_charge.
    "percent_80_charge_limit": {"ns": "system", "label": "80% charge limit", "verified": True,
                                "values": {"0": "Off", "1": "On"}},
    "charging_limit_greater_than_80": {"ns": "system", "label": "80% charge limit (Odin 2 key)",
                                       "values": {"0": "Off", "1": "On"}},
    "is_charging_separation": {"ns": "system", "label": "Charge separation (bypass)",
                               "values": {"0": "Off", "1": "On"}},
}
# Writable from the app (B-06). Verified on a real Thor 2026-10-15: fan_mode 4→5 took the fan
# from 4200 to 8700 RPM; performance_mode 0→2 raised the GPU floor from 401 to 615 MHz.
VENDOR_CONTROLS = {
    "performance_mode": ["0", "1", "2"],
    "fan_mode": ["1", "4", "5", "0"],
    "fan_thermal_management_area": ["CPU", "GPU"],
    "percent_80_charge_limit": ["0", "1"],
}

# Versions below these have a known problem worth an update. Checked against installed versionName.
MIN_VERSIONS = {
    "org.azahar_emu.azahar": {
        "version": "2126.2", "severity": "high", "source": "azahar_sec",
        "title": "Azahar has a security fix pending",
        "why": "Azahar 2120 to 2126.1.2 let a malicious 3DS file run code on the Thor with Azahar's permissions "
               "(advisory GHSA-h74v-5mw8-qg8r, high). 2126.2 fixes it. AzaharPlus 2126.2-A carries the same fix."},
}

VENDOR_KEY_HINT = r"(ayn|thor|fan|perf|performance|charg|controller|gamepad|trigger|button_layout|tcc|oled|burn|retro)"

# ES-DE folder name -> emulation "system" used for app coverage.
FOLDER_SYSTEM = {
    **{f: "retro" for f in (
        "nes", "fds", "snes", "sfc", "gb", "gbc", "gba", "n64", "genesis", "megadrive", "mastersystem",
        "gamegear", "segacd", "sega32x", "saturn", "pcengine", "pcenginecd", "tg16", "neogeo", "arcade",
        "mame", "fbneo", "atari2600", "atari7800", "lynx", "ngp", "ngpc", "wonderswan", "wonderswancolor",
        "virtualboy", "msx", "c64", "dos", "scummvm", "pico8", "pokemini", "colecovision", "intellivision")},
    "nds": "nds", "n3ds": "n3ds", "3ds": "n3ds",
    "psx": "psx", "ps2": "ps2", "psp": "psp", "ps3": "ps3", "psvita": "vita",
    "gc": "gc_wii", "ngc": "gc_wii", "wii": "gc_wii", "wiiu": "wiiu", "switch": "switch",
    "dreamcast": "dreamcast", "naomi": "dreamcast", "atomiswave": "dreamcast",
    "xbox": "xbox", "windows": "pc",
}

SYSTEMS = {
    "retro": {"name": "Retro systems", "core": True},
    "nds": {"name": "Nintendo DS", "core": True},
    "n3ds": {"name": "Nintendo 3DS", "core": True},
    "psx": {"name": "PlayStation", "core": True},
    "ps2": {"name": "PlayStation 2", "core": True},
    "psp": {"name": "PSP", "core": True},
    "gc_wii": {"name": "GameCube / Wii", "core": True},
    "switch": {"name": "Nintendo Switch", "core": True},
    "dreamcast": {"name": "Dreamcast", "core": False},
    "wiiu": {"name": "Wii U", "core": False},
    "ps3": {"name": "PlayStation 3", "core": False},
    "vita": {"name": "PS Vita", "core": False},
    "xbox": {"name": "Xbox", "core": False},
    "pc": {"name": "PC (Windows games)", "core": False},
}

# tier: recommended | good | fallback | outdated
# Package ids come from the Obtainium Emulation Pack (dual-screen v8.0.1) and Play Store listings.
APPS = {
    # --- Emulators -------------------------------------------------------
    "com.retroarch.aarch64": {"name": "RetroArch (AArch64)", "cat": "emulator", "systems": ["retro", "psx", "dreamcast"], "tier": "recommended"},
    "com.retroarch": {"name": "RetroArch (universal build)", "cat": "emulator", "systems": ["retro", "psx"], "tier": "good",
                      "note": "Play Store or buildbot universal build; the AArch64 build (com.retroarch.aarch64) is the recommended one on the Thor."},
    "com.retroarch.ra32": {"name": "RetroArch (32-bit)", "cat": "emulator", "systems": ["retro"], "tier": "outdated",
                           "replace": "com.retroarch.aarch64", "note": "32-bit build: slower and missing cores on a 64-bit chip."},
    "me.magnum.melondualds": {"name": "WatermelonDS", "cat": "emulator", "systems": ["nds"], "tier": "recommended",
                              "note": "Dual-screen melonDS fork (formerly melonDualDS)."},
    "me.magnum.melonds": {"name": "melonDS", "cat": "emulator", "systems": ["nds"], "tier": "good"},
    "me.magnum.melonds.nightly": {"name": "melonDS Nightly", "cat": "emulator", "systems": ["nds"], "tier": "good"},
    "com.dsemu.drastic": {"name": "DraStic", "cat": "emulator", "systems": ["nds"], "tier": "fallback",
                          "replace": "me.magnum.melondualds", "note": "No longer maintained; WatermelonDS handles both screens better."},
    "org.azahar_emu.azahar": {"name": "Azahar", "cat": "emulator", "systems": ["n3ds"], "tier": "recommended",
                              "note": "Set Landscape layout → Single Screen and Secondary display → Bottom Screen. "
                                      "The AzaharPlus fork's \"replace\" build uses this same package id."},
    "org.citra.emu": {"name": "Citra MMJ", "cat": "emulator", "systems": ["n3ds"], "tier": "fallback",
                      "note": "Older fork; keep only as a per-game fallback."},
    "org.citra.citra_emu": {"name": "Citra (official)", "cat": "emulator", "systems": ["n3ds"], "tier": "outdated", "replace": "org.azahar_emu.azahar"},
    "org.citra.citra_emu.canary": {"name": "Citra Canary", "cat": "emulator", "systems": ["n3ds"], "tier": "outdated", "replace": "org.azahar_emu.azahar"},
    "io.github.lime3ds.android": {"name": "Lime3DS", "cat": "emulator", "systems": ["n3ds"], "tier": "outdated",
                                  "replace": "org.azahar_emu.azahar", "note": "Lime3DS merged into Azahar."},
    "io.github.mandarine3ds.mandarine": {"name": "Mandarine", "cat": "emulator", "systems": ["n3ds"], "tier": "outdated", "replace": "org.azahar_emu.azahar"},
    "com.github.stenzek.duckstation": {"name": "DuckStation", "cat": "emulator", "systems": ["psx"], "tier": "good",
                                       "note": "Still runs great, but the Android app is frozen: no Android build since May 2025 and "
                                               "the developer said there won't be more. Keep a copy of the APK; RetroArch "
                                               "(SwanStation / Beetle PSX HW cores) is the maintained alternative."},
    "com.epsxe.ePSXe": {"name": "ePSXe", "cat": "emulator", "systems": ["psx"], "tier": "fallback", "replace": "com.github.stenzek.duckstation"},
    "com.armsx2": {"name": "ARMSX2", "cat": "emulator", "systems": ["ps2"], "tier": "recommended",
                   "note": "Open source, based on current PCSX2, monthly releases, RetroAchievements hardcore. The first pick for PS2 in 2026."},
    "xyz.aethersx2.android": {"name": "NetherSX2 / AetherSX2", "cat": "emulator", "systems": ["ps2"], "tier": "good",
                              "note": "Fine as a per-game fallback, but the NetherSX2 patch hasn't had a release since December 2025 "
                                      "(ARMSX2 is maintained). Make sure it's the NetherSX2 patch, not the abandoned AetherSX2 build."},
    "xyz.aethersx2.tturnip": {"name": "NetherSX2-Turnip", "cat": "emulator", "systems": ["ps2"], "tier": "good",
                              "note": "Owners report that Cocoon doesn't detect this build as a PS2 emulator."},
    "com.virtualapplications.play": {"name": "Play!", "cat": "emulator", "systems": ["ps2"], "tier": "fallback"},
    "org.ppsspp.ppsspp": {"name": "PPSSPP", "cat": "emulator", "systems": ["psp"], "tier": "recommended"},
    "org.ppsspp.ppssppgold": {"name": "PPSSPP Gold", "cat": "emulator", "systems": ["psp"], "tier": "recommended"},
    "org.dolphinemu.dolphinemu": {"name": "Dolphin", "cat": "emulator", "systems": ["gc_wii"], "tier": "recommended"},
    "org.dolphinemu.mmjr": {"name": "Dolphin MMJR", "cat": "emulator", "systems": ["gc_wii"], "tier": "outdated", "replace": "org.dolphinemu.dolphinemu"},
    "org.mm.jr": {"name": "Dolphin MMJR2", "cat": "emulator", "systems": ["gc_wii"], "tier": "outdated", "replace": "org.dolphinemu.dolphinemu"},
    "info.cemu.cemu": {"name": "Cemu (Dual-Screen)", "cat": "emulator", "systems": ["wiiu"], "tier": "good", "note": "Experimental port – expect bugs."},
    "dev.eden.eden_emulator": {"name": "Eden", "cat": "emulator", "systems": ["switch"], "tier": "recommended",
                               "note": "Install the Turnip driver Eden marks as recommended (GPU Driver Manager)."},
    "org.citron.citron_emu": {"name": "Citron Neo", "cat": "emulator", "systems": ["switch"], "tier": "good",
                              "note": "Second opinion for games Eden struggles with; no release since April 2026."},
    "org.yuzu.yuzu_emu": {"name": "yuzu", "cat": "emulator", "systems": ["switch"], "tier": "outdated", "replace": "dev.eden.eden_emulator", "note": "Discontinued in 2024."},
    "org.sudachi.sudachi_emu": {"name": "Sudachi", "cat": "emulator", "systems": ["switch"], "tier": "outdated", "replace": "dev.eden.eden_emulator"},
    "dev.suyu.suyu_emu": {"name": "suyu", "cat": "emulator", "systems": ["switch"], "tier": "outdated", "replace": "dev.eden.eden_emulator"},
    "org.stratoemu.strato": {"name": "Strato", "cat": "emulator", "systems": ["switch"], "tier": "outdated", "replace": "dev.eden.eden_emulator"},
    "emu.skyline": {"name": "Skyline", "cat": "emulator", "systems": ["switch"], "tier": "outdated", "replace": "dev.eden.eden_emulator"},
    "com.flycast.emulator": {"name": "Flycast", "cat": "emulator", "systems": ["dreamcast"], "tier": "recommended"},
    "aenu.aps3e": {"name": "aPS3e", "cat": "emulator", "systems": ["ps3"], "tier": "good", "note": "Experimental."},
    "net.rpcsx": {"name": "RPCSX", "cat": "emulator", "systems": ["ps3"], "tier": "good", "note": "Experimental."},
    "org.vita3k.emulator": {"name": "Vita3K", "cat": "emulator", "systems": ["vita"], "tier": "good"},
    "com.izzy2lost.x1box": {"name": "Xemu Android", "cat": "emulator", "systems": ["xbox"], "tier": "good"},
    # PC tiers checked against GitHub activity on 2026-10-21 (backlog B-33).
    "app.gamenative": {"name": "GameNative", "cat": "emulator", "systems": ["pc"], "tier": "recommended",
                       "note": "The easiest way to play your Steam library: sign in, install, play (Steam achievements, Workshop, "
                               "cloud saves). Built on Winlator, monthly releases. Use the standard APK: the Android 11+ "
                               "\"modern\" build has no D: drive and no non-Steam games."},
    "com.winlator": {"name": "Winlator", "cat": "emulator", "systems": ["pc"], "tier": "good",
                     "note": "A full Windows desktop for non-Steam games, GOG installers and tinkering. Usually fewer FPS than "
                             "GameHub, but easier on battery and heat."},
    "com.winlator.ludashi": {"name": "Winlator-Ludashi", "cat": "emulator", "systems": ["pc"], "tier": "good",
                             "note": "Maintained Winlator fork with the newest Vulkan renderer (GameNative borrowed it)."},
    "gamehub.lite": {"name": "GameHub Lite", "cat": "emulator", "systems": ["pc"], "tier": "good",
                     "note": "Often the highest FPS. Built from the closed-source GameHub with its tracking removed; "
                             "no release since July 2026."},
    "com.winlator.cmod": {"name": "Winlator CMOD", "cat": "emulator", "systems": ["pc"], "tier": "outdated",
                          "replace": "com.winlator.ludashi", "note": "No release since December 2025; Winlator-Ludashi is the maintained fork."},
    "org.scummvm.scummvm": {"name": "ScummVM", "cat": "emulator", "systems": ["retro"], "tier": "good"},
    # --- Frontends -------------------------------------------------------
    "rip.moth.cocoonshell": {"name": "Cocoon", "cat": "frontend", "tier": "recommended", "note": "Free, built for dual screens."},
    "org.es_de.frontend": {"name": "ES-DE", "cat": "frontend", "tier": "recommended", "note": "Paid (Patreon); great for huge libraries."},
    "com.iisulauncher": {"name": "iiSU", "cat": "frontend", "tier": "good", "note": "Alpha – 3DS-style dual-screen launcher."},
    "com.magneticchen.daijishou": {"name": "Daijishō", "cat": "frontend", "tier": "good", "note": "Single-screen only."},
    "com.k2.consolelauncher": {"name": "Console Launcher", "cat": "frontend", "tier": "good"},
    "org.pegasus_frontend.android": {"name": "Pegasus", "cat": "frontend", "tier": "good"},
    "com.nendo.argosy": {"name": "Argosy", "cat": "frontend", "tier": "good"},
    "com.neogamelab.neostation": {"name": "NeoStation", "cat": "frontend", "tier": "good"},
    "jr.brian.home": {"name": "Jarngreipr", "cat": "frontend", "tier": "good", "note": "Thor-focused launcher, pairs with Mjolnir."},
    # --- Utilities -------------------------------------------------------
    "dev.imranr.obtainium": {"name": "Obtainium", "cat": "utility", "tier": "recommended", "note": "Keeps every emulator updated from GitHub."},
    "dev.imranr.obtainium.fdroid": {"name": "Obtainium (F-Droid)", "cat": "utility", "tier": "recommended"},
    "pl.solidexplorer2": {"name": "Solid Explorer", "cat": "files", "tier": "recommended"},
    "com.mixplorer": {"name": "MiXplorer", "cat": "files", "tier": "recommended"},
    "com.mixplorer.silver": {"name": "MiXplorer Silver", "cat": "files", "tier": "recommended"},
    "ru.zdevs.zarchiver": {"name": "ZArchiver", "cat": "files", "tier": "recommended"},
    "com.github.catfriend1.syncthingfork": {"name": "Syncthing-Fork", "cat": "utility", "tier": "recommended", "note": "Sync saves with your PC."},
    "it.ottaviomiele.chd": {"name": "CHDroid", "cat": "utility", "tier": "good", "note": "Convert disc images to CHD on-device."},
    "xyz.blacksheep.mjolnir": {"name": "Mjolnir", "cat": "utility", "tier": "good"},
    "com.moonbench.bifrost": {"name": "Bifrost (LED control)", "cat": "utility", "tier": "good"},
    "app.nanostack.pixelguide": {"name": "Pixel Guide", "cat": "utility", "tier": "good"},
    "com.dualscreen.keyboard": {"name": "DS Keyboard", "cat": "utility", "tier": "good"},
    "com.esde.companion": {"name": "ES-DE Companion", "cat": "utility", "tier": "good"},
    "de.langerhans.odintools": {"name": "OdinTools", "cat": "utility", "tier": "fallback", "note": "Built for the Odin 2; Thor support is not official."},
    "com.producdevity.emureadylite": {"name": "EmuReady Lite", "cat": "utility", "tier": "good"},
    # --- Streaming -------------------------------------------------------
    "com.limelight.noir": {"name": "Artemis", "cat": "streaming", "tier": "recommended", "note": "Pair with Apollo on the PC."},
    "com.limelight": {"name": "Moonlight", "cat": "streaming", "tier": "recommended"},
    "com.valvesoftware.steamlink": {"name": "Steam Link", "cat": "streaming", "tier": "good"},
}

# Where to look for the latest version of each app (backlog B-03). Repos come from
# the Obtainium Emulation Pack; formats were checked against the live APIs on 2026-10-15.
_GH = lambda repo, **kw: {"type": "github", "repo": repo, **kw}
UPDATE_SOURCES = {
    # RetroArch and Dolphin publish their APKs on their own servers (checked 2026-10-16), Azahar and Eden in flavours:
    # the installer (B-25) builds the URL from the tag, and keeps the installed flavour.
    "com.retroarch.aarch64": _GH("libretro/RetroArch", apk_url="https://buildbot.libretro.com/stable/{version}/android/RetroArch_aarch64.apk"),
    "com.retroarch": _GH("libretro/RetroArch", apk_url="https://buildbot.libretro.com/stable/{version}/android/RetroArch.apk"),
    "me.magnum.melondualds": _GH("SapphireRhodonite/WatermelonDS"),
    "me.magnum.melonds": _GH("rafaelvcaetano/melonDS-android"),
    "me.magnum.melonds.nightly": _GH("rafaelvcaetano/melonDS-android", nightly=True),
    "org.azahar_emu.azahar": _GH("azahar-emu/azahar", flavors=["vanilla", "googleplay"]),
    "org.citra.emu": _GH("weihuoya/citra"),
    # GitHub only carries desktop builds now; comparing them with the Android app gave false "update" hits.
    "com.github.stenzek.duckstation": {"type": "frozen", "since": "2025-05",
                                       "note": "No Android builds since May 2025 and none planned. Keep a copy of your APK."},
    "xyz.aethersx2.android": _GH("Trixarian/NetherSX2-patch"),
    "xyz.aethersx2.tturnip": _GH("nckstwrt/NetherSX2-Turnip"),
    "com.armsx2": _GH("ARMSX2/ARMSX2"),
    "org.ppsspp.ppsspp": _GH("hrydgard/ppsspp"),
    "org.ppsspp.ppssppgold": _GH("hrydgard/ppsspp"),
    "org.dolphinemu.dolphinemu": {"type": "github_tags", "repo": "dolphin-emu/dolphin", "pattern": r"^\d{4}$",
                                  "apk_url": "https://dl.dolphin-emu.org/releases/{tag}/dolphin-{tag}.apk"},
    "info.cemu.cemu": _GH("SapphireRhodonite/cemu"),
    "dev.eden.eden_emulator": {"type": "json", "url": "https://stable.eden-emu.dev/latest/release.json",
                               "flavors": ["standard", "optimized", "legacy"]},
    "org.citron.citron_emu": _GH("citron-neo/emulator"),
    "com.flycast.emulator": _GH("flyinghead/flycast"),
    "aenu.aps3e": _GH("aenu1/aps3e"),
    "net.rpcsx": _GH("RPCSX/rpcsx-ui-android"),
    "org.vita3k.emulator": _GH("Vita3K/Vita3K-builds"),
    "com.izzy2lost.x1box": _GH("izzy2lost/xemu"),
    "com.winlator": _GH("brunodev85/winlator"),
    "com.winlator.cmod": _GH("coffincolors/winlator"),
    "com.winlator.ludashi": _GH("StevenMXZ/Winlator-Ludashi"),
    "app.gamenative": _GH("utkarshdalal/GameNative"),
    "gamehub.lite": _GH("Producdevity/gamehub-lite"),
    "rip.moth.cocoonshell": _GH("inssekt/CocoonFE"),
    "com.iisulauncher": _GH("iisu-network/iiSU"),
    "com.magneticchen.daijishou": _GH("TapiocaFox/Daijishou"),
    "org.pegasus_frontend.android": _GH("mmatyas/pegasus-frontend"),
    "com.nendo.argosy": _GH("rommapp/argosy-launcher"),
    "com.k2.consolelauncher": _GH("likeich/console-launcher"),
    "jr.brian.home": _GH("BrianJr03/Jarngreipr"),
    "dev.imranr.obtainium": _GH("ImranR98/Obtainium"),
    "dev.imranr.obtainium.fdroid": _GH("ImranR98/Obtainium"),
    "com.github.catfriend1.syncthingfork": _GH("researchxxl/syncthing-android"),
    "it.ottaviomiele.chd": _GH("Ottavio97/CHDroid"),
    "xyz.blacksheep.mjolnir": _GH("blacksheepmvp/mjolnir"),
    "com.moonbench.bifrost": _GH("Pollux-MoonBench/Bifrost"),
    "app.nanostack.pixelguide": _GH("rexmont/Pixel-Guide-Android"),
    "com.esde.companion": _GH("RobZombie9043/es-de-companion"),
    "de.langerhans.odintools": _GH("langerhans/OdinTools"),
    "com.limelight.noir": _GH("ClassicOldSong/moonlight-android"),
    "com.limelight": _GH("moonlight-stream/moonlight-android"),
}

CATEGORY_LABELS = {
    "emulator": "Emulator", "frontend": "Frontend", "utility": "Utility",
    "files": "File manager", "streaming": "Streaming",
}

DISC_EXTS = {"iso", "bin", "gdi", "img", "mdf", "cdi"}  # .cue sheets are not counted
DISC_SYSTEMS = {"psx", "ps2", "dreamcast", "saturn", "segacd", "pcenginecd", "gc", "wii"}
