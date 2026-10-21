"""Recommendation engine: snapshot -> findings + optimisation score.

A finding is a plain dict:
    id, category, title, status (pass|warn|fail|info|unknown),
    severity (high|medium|low), current, recommended, why, how[list],
    source (key into catalog.SOURCES), fix (optional id from fixes.FIXES),
    inferred (bool – based on a vendor key we have not verified on a Thor)

Only pass/warn/fail count toward the score; info and unknown are context.
"""

from __future__ import annotations

import re
import time
from datetime import date

from . import catalog, emuconfig, hygiene, storage
from .catalog import APPS, FOLDER_SYSTEM, SYSTEMS, VENDOR_KEYS
from .fixes import FIXES
from .rules_base import finding

WEIGHT = {"high": 3, "medium": 2, "low": 1}
STATUS_FACTOR = {"pass": 1.0, "warn": 0.4, "fail": 0.0}
CATEGORIES = [
    ("firmware", "Firmware & system"),
    ("performance", "Performance & thermals"),
    ("settings", "Android settings"),
    ("apps", "Apps & emulators"),
    ("emulators", "Emulator settings"),
    ("library", "Game library"),
    ("health", "Battery & storage"),
]




def display_name(ident: dict) -> str:
    man, model = ident.get("manufacturer") or "", ident.get("model") or ""
    name = model if model.lower().startswith(man.lower()) else f"{man} {model}"
    return name.strip() or "Unknown"


def _ver_tuple(v: str):
    return tuple(int(x) for x in re.findall(r"\d+", v or ""))


def _float(v, default=None):
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


# --------------------------------------------------------------------------- firmware
def check_firmware(s: dict) -> list[dict]:
    ident, hw = s["identity"], s["hardware"]
    out = []
    is_thor = "thor" in " ".join([ident["model"], ident["device"], ident["product"], ident["vendor_name"]]).lower()
    out.append(finding(
        "device_identity", "firmware", "Console identified as an AYN Thor",
        "pass" if is_thor else "warn", "medium",
        current=display_name(ident),
        recommended="AYN Thor",
        why="All recommendations below are tuned for the Thor. On another device some checks may not apply.",
        source="rh"))

    variant = hw.get("variant")
    if variant:
        v = catalog.VARIANTS[variant]
        out.append(finding(
            "variant", "firmware", f"Hardware variant: Thor {variant}", "info",
            current=f'{hw["soc_name"]} ({hw.get("soc_raw") or hw["soc_model"]}), {hw["ram_gb"]} GB RAM',
            recommended=f'Thor {variant}: {v["ram"]} GB RAM, {v["storage"]}',
            why=("The Lite (Snapdragon 865) needs lighter settings: lighter RetroArch cores, conservative Switch/Wii U/PC."
                 if variant == "Lite" else
                 f"Snapdragon 8 Gen 2 + {v['ram']} GB: every guide recommendation applies, including Switch and PS2 upscaling."),
            source="junub"))

    latest = catalog.LATEST_FIRMWARE
    fw = ident.get("firmware_version")
    if fw:
        cmp = (_ver_tuple(fw) > _ver_tuple(latest["version"])) - (_ver_tuple(fw) < _ver_tuple(latest["version"]))
        out.append(finding(
            "firmware_version", "firmware", "Thor firmware is up to date",
            "warn" if cmp < 0 else "pass", "high",
            current=f'v{fw}', recommended=f'≥ v{latest["version"]} ({latest["date"]})',
            why=("Recent OTAs added custom fan curves, more aggressive smart-fan behaviour in High performance mode, "
                 "OLED anti-burn-in, 80% charge limit and Wi-Fi stability fixes."),
            how=["Settings → System → Thor OTA → Check Version → Download", "Power-cycle after the update (battery % may reset)."],
            source="ota"))
    else:
        out.append(finding(
            "firmware_version", "firmware", "Thor firmware version", "unknown", "high",
            current=ident.get("display_id") or "not found", recommended=f'≥ v{latest["version"]}',
            why="The firmware version is not exposed in a property we recognise. Check it on the console.",
            how=["Settings → System → Thor OTA → Check Version"], source="ota"))

    out.append(finding(
        "android_version", "firmware", "Android version", "info",
        current=f'Android {ident["android"]} (API {ident["sdk"]})' if ident["android"] else "Unknown",
        recommended="Android 13 (stock Thor OS)",
        why="AYN ships the Thor on Android 13. Custom ROMs / Linux (ROCKNIX) exist but are out of scope for this check.",
        source="pmos"))

    patch = ident.get("security_patch")
    if patch:
        try:
            age = (date.today() - date.fromisoformat(patch)).days
        except ValueError:
            age = None
        if age is not None:
            out.append(finding(
                "security_patch", "firmware", "Security patch level", "info",
                current=f"{patch} ({age // 30} months old)",
                why="Security patches only arrive through AYN OTAs. Avoid using the Thor for banking or sensitive accounts if it falls far behind."))
    return out


# --------------------------------------------------------------------------- performance
def _vendor(s: dict, key: str):
    meta = VENDOR_KEYS[key]
    raw = s["settings"][meta["ns"]].get(key)
    return raw, (meta["values"].get(raw, f"value {raw}") if raw is not None else None)


def _inferred(key: str) -> bool:
    return not VENDOR_KEYS[key].get("verified")


def check_performance(s: dict) -> list[dict]:
    out = []
    raw, label = _vendor(s, "performance_mode")
    if raw is not None:
        hw = s.get("ayn_hw") or {}
        out.append(finding(
            "performance_mode", "performance", "Performance mode", "info",
            current=label + (f' · GPU floor {hw["gpu_min_mhz"]} MHz' if hw.get("gpu_min_mhz") else ""),
            recommended="Standard as the default · High as a per-app profile for PS2, GameCube and Switch emulators",
            why=("High doesn't unlock faster clocks: on a real Thor it only lifts the GPU floor from 401 to 615 MHz, which "
                 "smooths ramp-up but costs heat and battery all the time. The Thor remembers performance, fan and controller "
                 "style per app, so set High once on the heavy emulators and leave the global mode on Standard."),
            how=["Open the heavy emulator, swipe in from the right edge (floating icon) → set Performance to High for this app",
                 "Global mode: Device page → AYN controls, or the AYN button → Settings → Performance Mode"],
            source="rh", inferred=_inferred("performance_mode")))
    raw, label = _vendor(s, "fan_mode")
    if raw is not None:
        status = "warn" if raw == "0" else "pass" if raw in ("4", "5") else "info"
        hw = s.get("ayn_hw") or {}
        rpm = f' · {hw["fan_rpm"]} RPM ({hw["fan_duty_pct"]}% duty)' if hw.get("fan_rpm") is not None and hw.get("fan_duty_pct") is not None else ""
        out.append(finding(
            "fan_mode", "performance", "Fan mode keeps the SoC cool", status, "medium",
            current=label + rpm, recommended="Smart with an edited curve · Sport for the heaviest games",
            fix="fan_smart" if raw in ("0", "1") else None,
            why=("Since firmware 1.0.0.360 Smart mode accepts a custom curve, and that's what the guides settle on. "
                 "70–80 °C under load is normal for the 8 Gen 2. If you see the 90s, make the curve steeper or use Sport."),
            how=["Device page → AYN controls, or Quick settings → Fan → Smart → Edit to tune the curve",
                 "Keep the rear vents clear when docked"],
            source="rh", inferred=_inferred("fan_mode")))
    raw, label = _vendor(s, "fan_thermal_management_area")
    if raw is not None:
        out.append(finding(
            "fan_reference", "performance", "Fan curve reference sensor", "info",
            current=f"{label} temperature", recommended="GPU temperature for emulation",
            why=("Smart mode's custom curve reacts to one sensor. Upscaled PS2, GameCube and Switch games load the GPU "
                 "hardest, so one guide recommends basing the curve on the GPU. Only one source says this, so it's a hint, not a rule. "
                 "The reference only matters in Smart mode."),
            how=["Device page → AYN controls → Fan curve reference → GPU",
                 "Or Quick settings → Fan → Smart → Edit → reference GPU → Save (saving there also switches the fan to Smart)"],
            source="junub", inferred=_inferred("fan_thermal_management_area")))

    cpu = s["hardware"].get("cpu") or []
    capped = [c for c in cpu if c["max_mhz"] and c["cap_mhz"] and c["cap_mhz"] < c["max_mhz"] * 0.95]
    if cpu:
        out.append(finding(
            "cpu_caps", "performance", "CPU clusters run at full speed", "info" if capped else "pass", "low",
            current=", ".join(f'{c["policy"]}: {c["cap_mhz"] if c["cap_mhz"] is not None else "restricted"}/{c["max_mhz"]} MHz'
                              for c in cpu),
            why=("Some clusters are capped below their maximum. This is normal in Standard mode or when the device is warm."
                 if capped else "No frequency caps detected.")))

    thermal = s.get("thermal") or {}
    if thermal.get("status") is not None:
        st = thermal["status"]
        hottest = max(thermal["temps"], key=lambda t: t["value"], default=None)
        out.append(finding(
            "thermal_status", "performance", "No thermal throttling", "pass" if st == 0 else "warn" if st <= 2 else "fail",
            "medium", current=f'{thermal["status_label"]}' + (f' · hottest sensor {hottest["name"]} {hottest["value"]} °C' if hottest else ""),
            why="Android reports throttling through the thermal service. Anything above 'None' means the SoC is slowing itself down.",
            how=["Switch fan to Smart/Sport", "Lower the emulator's internal resolution", "Avoid playing while fast-charging"]))

    gpu = s["hardware"].get("gpu") or {}
    if gpu.get("renderer"):
        out.append(finding(
            "gpu_driver", "performance", "GPU driver", "info",
            current=f'{gpu["renderer"]} · driver {gpu.get("driver") or "?"}',
            why=("This is the system Qualcomm driver. Switch/3DS/PS2 emulators can load Turnip (Mesa) drivers per game: "
                 "install the build Eden marks as recommended, but keep the stock driver for games that prefer it."),
            source="junub"))

    peak = _float(s["settings"]["system"].get("peak_refresh_rate"))
    max_supported = max((f for d in s.get("displays") or [] for f in d.get("supported_fps", [])), default=None)
    if peak:
        inst = installed_map(s)
        dual = sorted({APPS[p]["name"] for p in inst if APPS.get(p, {}).get("tier") != "outdated"
                       and set(APPS.get(p, {}).get("systems", [])) & {"nds", "n3ds", "wiiu"}})
        why = ("Both Thor panels expose 60 and 120 Hz modes, and Android switches between them up to this cap. "
               "Emulators run at 60 fps, so 120 Hz only helps menus, 2D scrolling and native Android games, and it costs battery.")
        if dual and peak > 61:
            why += (f" You have dual-screen emulators ({', '.join(dual)}): owners report the bottom screen tearing in DS and "
                    "3DS games at 120 Hz, so drop to 60 Hz while playing them.")
        out.append(finding(
            "refresh_rate", "performance", "Refresh-rate setting", "info",
            current=f"Capped at {round(peak)} Hz" + (f" (panels support up to {max_supported} Hz)" if max_supported else ""),
            recommended="60 Hz for DS / 3DS / Wii U and 3D games · 120 Hz for the UI and 2D",
            why=why,
            how=["AYN button → Control Center → 120 FPS mode off before a DS/3DS session",
                 "Or Quick settings → refresh-rate tile / Settings → Display → Smooth display"], source="junub"))
    return out


# --------------------------------------------------------------------------- android settings
def check_settings(s: dict) -> list[dict]:
    g, sy = s["settings"]["global"], s["settings"]["system"]
    out = []
    scales = [_float(g.get(k), 1.0) for k in ("window_animation_scale", "transition_animation_scale", "animator_duration_scale")]
    out.append(finding(
        "animations", "settings", "Snappy UI animations (0.5×)", "pass" if max(scales) <= 0.5 else "warn", "low",
        current=" / ".join(f"{x:g}×" for x in scales), recommended="0.5× (or off)",
        why="Halving the three animation scales makes the whole UI and frontends feel faster.",
        how=["Settings → About → tap Build number 7×", "Developer options → Window / Transition / Animator scale → 0.5×"],
        source="junub", fix="animations_half"))

    timeout = int(_float(sy.get("screen_off_timeout"), 0) or 0)
    out.append(finding(
        "screen_timeout", "settings", "Screen timeout long enough for cutscenes",
        "pass" if timeout >= 600000 else "warn", "medium",
        current=f"{timeout // 60000} min" if timeout >= 60000 else f"{timeout // 1000} s",
        recommended="30 min",
        why="A short timeout turns the screen off during cutscenes or long loading screens when you are not touching the controls.",
        how=["Settings → Display → Screen timeout → 30 minutes"], source="junub", fix="screen_timeout_30m"))

    zen = g.get("zen_mode", "0")
    out.append(finding(
        "dnd", "settings", "Do Not Disturb enabled", "pass" if zen != "0" else "warn", "low",
        current="On" if zen != "0" else "Off", recommended="On",
        why="It's a console, not a phone: notifications popping over a game steal focus and frames.",
        how=["Settings → Notifications → Do Not Disturb → On"], source="junub"))

    lock = s.get("lockscreen_disabled")
    if lock is not None:
        out.append(finding(
            "screen_lock", "settings", "Screen lock", "info",
            current="None" if lock else "Enabled",
            recommended="None for a couch console · keep a PIN if it leaves the house with accounts on it",
            why="Guides disable the lock for instant resume. That's a trade-off: anyone holding the Thor can open your Google account.",
            source="junub"))

    if g.get("adb_wifi_enabled") == "1":
        out.append(finding(
            "wireless_debugging", "settings", "Wireless debugging is on", "info",
            current="On", recommended="Off when you're done with Thor Analyzer",
            why="Anyone on your network still needs your pairing approval, but turning it off when unused is good hygiene.",
            how=["Settings → System → Developer options → Wireless debugging → Off"]))

    for key in ("trigger_input_mode", "flip_button_layout"):
        raw, label = _vendor(s, key)
        if raw is not None:
            out.append(finding(
                key, "settings", VENDOR_KEYS[key]["label"], "info", current=label,
                why=("Standard = Nintendo layout (A on the right). PC streaming apps expect Xbox layout; "
                     "always double-check A/B/X/Y after auto-mapping in each emulator."
                     if key == "flip_button_layout" else
                     "Analog triggers are best for racing games and streaming; Digital for emulators that expect buttons."),
                source="junub", inferred=True))

    key = "percent_80_charge_limit"
    raw, label = _vendor(s, key)
    if raw is None:
        key = "charging_limit_greater_than_80"
        raw, label = _vendor(s, key)
    if raw is not None:
        kernel = (s.get("ayn_hw") or {}).get("charge_limit_kernel")
        out.append(finding(
            "charge_limit", "health", "80% charge limit", "pass" if raw == "1" else "info", "low",
            current=label + (f" (kernel: {'active' if kernel == 1 else 'inactive'})" if kernel is not None else ""),
            recommended="On if the Thor mostly lives on a charger or dock",
            why="Keeping a Li-ion battery at 100% on a charger ages it faster.",
            how=["Device page → AYN controls, or Settings → Thor Settings → Charging → 80% charge limit"],
            source="junub", inferred=_inferred(key)))
    return out


# --------------------------------------------------------------------------- apps
def installed_map(s: dict) -> dict[str, dict]:
    return {a["package"]: a for a in s.get("apps") or []}


def library_systems(s: dict) -> dict[str, int]:
    counts: dict[str, int] = {}
    for folder, info in (s.get("library") or {}).get("systems", {}).items():
        sysid = FOLDER_SYSTEM.get(folder)
        if sysid and info["games"]:
            counts[sysid] = counts.get(sysid, 0) + info["games"]
    return counts


def coverage(s: dict) -> list[dict]:
    """Per-system emulator coverage matrix shown on the Apps page."""
    inst = installed_map(s)
    games = library_systems(s)
    rows = []
    for sysid, meta in SYSTEMS.items():
        apps = [{"package": p, "name": a["name"], "tier": a["tier"], "installed": p in inst}
                for p, a in APPS.items() if sysid in a.get("systems", [])]
        installed = [a for a in apps if a["installed"]]
        best = next((a for a in apps if a["tier"] == "recommended"), None)
        if any(a["tier"] == "recommended" for a in installed):
            state = "optimal"
        elif any(a["tier"] in ("good", "fallback") for a in installed):
            state = "ok"
        elif installed:
            state = "outdated"
        else:
            state = "missing"
        rows.append({"system": sysid, "name": meta["name"], "core": meta["core"], "state": state,
                     "games": games.get(sysid, 0), "installed": installed,
                     "recommended": [a for a in apps if a["tier"] == "recommended"]
                     or [a for a in apps if a["tier"] == "good"], "best": best})
    return rows


def check_apps(s: dict) -> list[dict]:
    inst = installed_map(s)
    out = []
    has = lambda *pkgs: [p for p in pkgs if p in inst]

    ob = has("dev.imranr.obtainium", "dev.imranr.obtainium.fdroid")
    out.append(finding(
        "obtainium", "apps", "Obtainium manages emulator updates", "pass" if ob else "warn", "high",
        current="Installed" if ob else "Not installed", recommended="Obtainium + RJNY Emulation Pack (dual-screen JSON)",
        why="Most Android emulators ship on GitHub, not the Play Store. Obtainium tracks their releases and updates them for you.",
        how=["Download app-release.apk from github.com/ImranR98/Obtainium/releases",
             "Import the *dual-screen* JSON from the RJNY Obtainium Emulation Pack releases",
             "Add a GitHub fine-grained token in Obtainium settings to avoid the rate limit"],
        source="pack"))

    for row in coverage(s):
        sysid, n = row["system"], row["games"]
        rec = ", ".join(a["name"] for a in row["recommended"]) or "—"
        if row["state"] == "optimal" or (row["state"] == "outdated" and not n):
            continue  # outdated apps get their own finding below
        if row["state"] == "missing":
            if n:
                out.append(finding(
                    f"cov_{sysid}", "apps", f'{row["name"]}: games found but no emulator', "fail", "high",
                    current=f"{n} game{'s' if n > 1 else ''}, no emulator", recommended=rec,
                    why="Your library contains games for this system but nothing installed can run them.",
                    how=["Install it from Obtainium (Emulation Pack)"], source="junub"))
            elif row["core"]:
                out.append(finding(
                    f"cov_{sysid}", "apps", f'{row["name"]}: no emulator installed', "info",
                    current="Not installed", recommended=rec,
                    why="Optional – only needed if you play this system.", source="junub"))
            continue
        names = ", ".join(a["name"] for a in row["installed"])
        out.append(finding(
            f"cov_{sysid}", "apps", f'{row["name"]}: best-in-class emulator',
            "warn" if (n or row["core"]) else "info", "medium" if n else "low",
            current=names, recommended=rec,
            why=(row["best"] or {}).get("note") or APPS.get((row["best"] or {}).get("package"), {}).get("note")
                or "The community-recommended emulator for the Thor gives better dual-screen support, speed or maintenance.",
            source="junub"))

    for pkg, app in inst.items():
        meta = APPS.get(pkg)
        if meta and meta["tier"] == "outdated":
            repl = APPS.get(meta.get("replace"), {}).get("name", "a maintained alternative")
            out.append(finding(
                f"outdated_{pkg}", "apps", f'{meta["name"]} is outdated', "warn", "medium",
                current=f'{meta["name"]} {app.get("version_name") or ""}'.strip(), recommended=repl,
                why=meta.get("note") or "This project is no longer maintained; its successor is faster and more compatible.",
                how=[f"Install {repl}, migrate saves, then uninstall {meta['name']}"], source="junub"))

    for pkg, req in catalog.MIN_VERSIONS.items():
        app = inst.get(pkg)
        have = _ver_tuple((app or {}).get("version_name"))
        if app and have and have < _ver_tuple(req["version"]):
            out.append(finding(
                f"minver_{pkg}", "apps", req["title"], "warn", req["severity"],
                current=f'{APPS.get(pkg, {}).get("name", pkg)} {app.get("version_name")}', recommended=f'≥ {req["version"]}',
                why=req["why"], how=["Update it from Obtainium or the project's release page"], source=req["source"]))

    if "app.gamenative" in inst:
        out.append(finding(
            "gamenative_setup", "apps", "GameNative: recommended setup for the Thor", "info",
            current="Not checked yet (container settings aren't read over adb)",
            recommended="Default Turnip driver, DXVK (VKD3D for DX12), FEXCore Intermediate, 720p + CAS, Xbox gamepad",
            why="GameNative's defaults already suit the Thor's Adreno 740. Change the default config before installing games, "
                "because it only applies to games installed afterwards; tune single games with Edit container.",
            how=["Settings → Modify Default Config, before installing games (installed games keep their own container)",
                 "Graphics: keep the default driver (Wrapper + Turnip 26.0.0; R6 and R8 run on the Thor). "
                 "Change it only for one game that glitches, and keep the driver and DXVK versions as GameNative pairs them",
                 "Graphics → DX wrapper: DXVK for DirectX 9–11 games, VKD3D for DirectX 12 games",
                 "Emulation: FEXCore preset Intermediate for 64-bit games (Stability works but is very slow; "
                 "Box64 was much slower in Thor tests)",
                 "General → Screen size: keep 720p and turn on Graphics → Sharpness Boost → CAS; use 1080p only for light games",
                 "Environment → DXVK_FRAME_RATE: 60 (or 30 for heavy games) saves battery and heat",
                 "AYN per-game profile (swipe in from the right edge in GameNative): Gamepad Xbox style, "
                 "Performance High, fan Smart or Sport",
                 "Set the display to 120 Hz before you start a game",
                 "Settings → Downloads & Storage: keep the default download speed (Blazing only heats the Thor); "
                 "keep games on internal storage",
                 "Game won't start? Look it up on EmuReady (filter: GameNative), then fix it per game with Edit container "
                 "(e.g. General → Unpack files)",
                 "Back up your saves before trying the beta Bionic Steam (online play) mode"],
            source="joey_gn"))

    fe = [APPS[p]["name"] for p in inst if APPS.get(p, {}).get("cat") == "frontend"]
    out.append(finding(
        "frontend", "apps", "A game frontend is installed", "pass" if fe else "warn", "medium",
        current=", ".join(fe) or "None", recommended="Cocoon (free, dual-screen) or ES-DE",
        why=("A frontend turns the Thor into a console: one library, box art, per-system emulator choice. Cocoon is built "
             "for the two screens; ES-DE is steadier with very large libraries. Owners are split, so pick what feels right."),
        source="junub"))
    if fe:
        home = s.get("home")
        is_fe_home = home in inst and APPS.get(home, {}).get("cat") == "frontend"
        out.append(finding(
            "frontend_home", "apps", "Frontend set as Home app", "pass" if is_fe_home else "info", "low",
            current=APPS.get(home, {}).get("name", home or "Unknown"), recommended=fe[0],
            why="Pressing Home then lands on your game library instead of the Android launcher.",
            how=["Settings → Apps → Default apps → Home app"], source="junub"))

    fm = [APPS[p]["name"] for p in inst if APPS.get(p, {}).get("cat") == "files"]
    out.append(finding(
        "file_manager", "apps", "A capable file manager is installed", "pass" if fm else "warn", "low",
        current=", ".join(fm) or "Stock only", recommended="Solid Explorer or MiXplorer + ZArchiver",
        why="The stock file manager makes moving ROMs, BIOS and saves painful.", source="rh"))

    if not has("com.github.catfriend1.syncthingfork"):
        out.append(finding(
            "save_sync", "apps", "Save backup / sync", "info", current="Syncthing not installed",
            recommended="Syncthing-Fork to mirror saves to your PC or NAS",
            why="Saves only live on the Thor until you back them up.", source="pack"))
    return out


# --------------------------------------------------------------------------- library
def check_library(s: dict) -> list[dict]:
    lib = s.get("library") or {}
    out = []
    if not lib.get("roots"):
        out.append(finding(
            "rom_folder", "library", "ROM folder found", "info", current="No ROMs folder on internal storage or SD",
            recommended="ES-DE folder structure (roms/nds, roms/n3ds, roms/ps2…)",
            why="Frontends (Cocoon, ES-DE, iiSU) and emulators all understand the ES-DE folder names.",
            how=["Download roms.zip from github.com/retrogamecorps/ES-DE-Directories", "Unzip to the root of your microSD card"],
            source="esde_dirs"))
        return out

    systems = lib["systems"]
    roots = ", ".join(r["path"] for r in lib["roots"])
    out.append(finding("rom_folder", "library", "ROM folder found", "pass", "low", current=roots, source="esde_dirs"))

    on_sd = any(r["path"].startswith("/storage/") and "emulated" not in r["path"] for r in lib["roots"])
    if not on_sd:
        out.append(finding(
            "rom_on_sd", "library", "Library lives on the microSD card", "info",
            current="Internal storage", recommended="microSD (exFAT)",
            why=("Retro, DS and PSP games are happy on a microSD card, which leaves internal storage for apps and shader caches. "
                 "Internal storage is much faster, though, so keeping PS2, GameCube, Switch and PC games there is fine, "
                 "and PC games in particular can crash when run from the card."),
            source="junub"))

    n3ds = systems.get("n3ds") or systems.get("3ds")
    if n3ds and n3ds["exts"].get("3ds"):
        # Azahar dropped .3ds in 2120 and restored it in 2124.3 (2026-01-29). Encrypted dumps never boot.
        az = installed_map(s).get("org.azahar_emu.azahar")
        az_v = _ver_tuple((az or {}).get("version_name"))
        too_old = bool(az and az_v and az_v < (2124, 3))
        out.append(finding(
            "n3ds_format", "library", "3DS games are in a bootable format", "warn" if too_old else "info",
            "medium" if too_old else "low",
            current=f'{n3ds["exts"]["3ds"]} × .3ds' + (f' · Azahar {az["version_name"]}' if too_old else ""),
            recommended="Azahar ≥ 2124.3 with decrypted dumps" if too_old else "Decrypted dumps · optionally compressed to .zcci",
            why=("Your Azahar is older than 2124.3, which doesn't open .3ds files. Update it (renaming to .cci is no longer needed)."
                 if too_old else
                 "Azahar 2124.3 and later open .3ds files again, so there's no need to rename them to .cci. Encrypted dumps "
                 "still won't boot. Azahar 2123+ can also store games compressed (.zcci / .zcia) to save space."),
            how=["Update Azahar"] if too_old else ["If a game doesn't appear or boot, it's an encrypted dump: re-dump it decrypted"],
            source="azahar_3ds"))

    nds = systems.get("nds")
    if nds and nds["exts"].get("nds", 0) >= 5:
        out.append(finding(
            "nds_zip", "library", "DS games are compressed", "info",
            current=f'{nds["exts"]["nds"]} uncompressed .nds', recommended=".zip",
            why="melonDS/WatermelonDS and DraStic read zipped .nds directly, saving a lot of space.", source="rgc"))

    disc = {f: sum(c for e, c in info["exts"].items() if e in catalog.DISC_EXTS)
            for f, info in systems.items() if f in catalog.DISC_SYSTEMS}
    chd = {f: n for f, n in disc.items() if n and f not in ("gc", "wii")}
    if chd:
        out.append(finding(
            "chd", "library", "Disc games use CHD compression", "info",
            current=", ".join(f"{f}: {n} image{'s' if n > 1 else ''}" for f, n in chd.items()), recommended=".chd",
            why="CHD is lossless, single-file and supported by DuckStation, NetherSX2/ARMSX2, Flycast and RetroArch.",
            how=["Convert on PC with chdman, or on-device with CHDroid"], source="pack"))
    rvz = {f: n for f, n in disc.items() if n and f in ("gc", "wii")}
    if rvz:
        out.append(finding(
            "rvz", "library", "GameCube/Wii games use RVZ", "info",
            current=", ".join(f"{f}: {n} ISO" for f, n in rvz.items()), recommended=".rvz",
            why="Dolphin's RVZ format is lossless and often less than half the size of an ISO.",
            how=["Dolphin → long-press a game → Convert File → RVZ"]))

    bios = lib.get("bios_files") or []
    needs_bios = [f for f in ("psx", "ps2", "segacd", "saturn") if systems.get(f, {}).get("files")]
    if needs_bios:
        out.append(finding(
            "bios", "library", "BIOS files present", "pass" if bios else "warn", "medium",
            current=f"{len(bios)} files in roms/bios", recommended="BIOS for " + ", ".join(needs_bios),
            why="PS1, PS2, Sega CD and Saturn emulators need the console BIOS to boot games.",
            how=["Put BIOS files in roms/bios", "RetroArch → Settings → Directory → System/BIOS → roms/bios"], source="junub"))
    if systems.get("switch", {}).get("files"):
        has_keys = any(b.lower().endswith("prod.keys") for b in bios)
        out.append(finding(
            "switch_keys", "library", "Switch keys & firmware available", "pass" if has_keys else "info", "low",
            current="prod.keys found" if has_keys else "No prod.keys in roms/bios",
            why="Eden needs prod.keys and a matching firmware. If you already installed them inside Eden, ignore this.",
            source="junub"))
    return out


# --------------------------------------------------------------------------- health
def check_health(s: dict) -> list[dict]:
    out = []
    b = s.get("battery") or {}
    if b.get("health"):
        out.append(finding(
            "battery_health", "health", "Battery health", "pass" if b["health"] == "Good" else "fail", "high",
            current=b["health"] + (f' · {b["soh_pct"]}% capacity' if b.get("soh_pct") else "")
            + (f' · {b["cycle_count"]} cycles' if b.get("cycle_count") else "")))
    if b.get("soh_pct") and b["soh_pct"] < 80:
        out.append(finding(
            "battery_soh", "health", "Battery capacity above 80%", "warn", "medium", current=f'{b["soh_pct"]}%',
            why="Below 80% AYN firmware unlocks the 5V2A / 9V2A charge limits to slow further wear.", source="ota"))
    if b.get("temperature_c") is not None:
        t = b["temperature_c"]
        out.append(finding(
            "battery_temp", "health", "Battery temperature", "pass" if t < 40 else "warn" if t < 45 else "fail", "medium",
            current=f"{t:.1f} °C", recommended="< 40 °C",
            why="Heat is what ages batteries fastest. Avoid heavy games while fast-charging."))

    data = s["storage"].get("data")
    if data and data["total_kb"]:
        free = data["avail_kb"] / data["total_kb"] * 100
        out.append(finding(
            "storage_free", "health", "Internal storage has headroom", "pass" if free >= 15 else "warn" if free >= 5 else "fail",
            "medium", current=f'{free:.0f}% free ({data["avail_kb"] / 1024 / 1024:.1f} GB)', recommended="≥ 15% free",
            why="Android slows down and emulators fail to write shader caches or saves when storage is almost full."))
    out.append(finding(
        "sd_card", "health", "microSD card inserted", "pass" if s["storage"].get("sd_card") else "info", "low",
        current="Yes" if s["storage"].get("sd_card") else "No", recommended="Large exFAT card for the game library",
        source="junub"))
    return out


CHECKS = [check_firmware, check_performance, check_settings, check_apps, check_library, hygiene.check, check_health, storage.check]


def score(findings: list[dict]) -> dict:
    total = got = 0.0
    counts = {"pass": 0, "warn": 0, "fail": 0, "info": 0, "unknown": 0}
    for f in findings:
        counts[f["status"]] = counts.get(f["status"], 0) + 1
        if f["status"] in STATUS_FACTOR:
            w = WEIGHT[f["severity"]]
            total += w
            got += w * STATUS_FACTOR[f["status"]]
    value = round(got / total * 100) if total else None
    grade = (None if value is None else "Excellent" if value >= 90 else "Good" if value >= 75
             else "Needs attention" if value >= 50 else "Poor")
    return {"value": value, "grade": grade, "counts": counts}


def vendor_controls(s: dict) -> list[dict]:
    """Current value + allowed options for each writable AYN setting (B-06)."""
    out = []
    for key, allowed in catalog.VENDOR_CONTROLS.items():
        meta = VENDOR_KEYS[key]
        raw = s["settings"][meta["ns"]].get(key)
        if raw is None:
            continue
        out.append({"key": key, "label": meta["label"], "value": raw,
                    "options": [{"value": v, "label": meta["values"].get(v, v)} for v in allowed]})
    return out


def analyse(snapshot: dict) -> dict:
    emu = emuconfig.audit(snapshot)
    findings = [f for check in CHECKS for f in check(snapshot)] + [f for e in emu for f in e["findings"]]
    order = {"fail": 0, "warn": 1, "unknown": 2, "info": 3, "pass": 4}
    sev = {"high": 0, "medium": 1, "low": 2}
    findings.sort(key=lambda f: (order[f["status"]], sev[f["severity"]]))
    return {
        "generated_at": int(time.time()),
        "score": score(findings),
        "findings": findings,
        "coverage": coverage(snapshot),
        "categories": [{"id": c, "label": l} for c, l in CATEGORIES],
        "sources": {k: {"label": v[0], "url": v[1]} for k, v in catalog.SOURCES.items()},
        "vendor_settings": vendor_settings(snapshot),
        "folder_systems": FOLDER_SYSTEM,
        "app_catalog": {p: {"name": a["name"], "cat": a["cat"], "tier": a["tier"], "note": a.get("note")}
                        for p, a in APPS.items()},
        "fixes": {k: v["label"] for k, v in FIXES.items()},
        "latest_firmware": catalog.LATEST_FIRMWARE,
        "reference_specs": catalog.REFERENCE_SPECS,
        "emulator_audit": emu,
        "storage": storage.report(snapshot),
        "vendor_controls": vendor_controls(snapshot),
        "ayn_hw": snapshot.get("ayn_hw") or {},
    }


def vendor_settings(s: dict) -> list[dict]:
    """Known AYN keys (decoded) plus anything that *looks* vendor-specific."""
    rows, seen = [], set()
    for key, meta in VENDOR_KEYS.items():
        raw = s["settings"][meta["ns"]].get(key)
        if raw is not None:
            seen.add((meta["ns"], key))
            rows.append({"ns": meta["ns"], "key": key, "value": raw, "label": meta["label"],
                         "decoded": meta["values"].get(raw), "known": True})
    hint = re.compile(catalog.VENDOR_KEY_HINT, re.I)
    for ns, table in s["settings"].items():
        for key, value in sorted(table.items()):
            if (ns, key) not in seen and hint.search(key):
                rows.append({"ns": ns, "key": key, "value": value, "label": None, "decoded": None, "known": False})
    return rows
