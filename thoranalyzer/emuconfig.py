"""Per-emulator configuration audit (backlog B-04).

Reads emulator config files from /sdcard/Android/data/<pkg>/ over adb and checks
them against the setup guides. Privacy: files are filtered *on the device* to the
whitelisted keys below, so secrets in the same files (e.g. retroarch.cfg holds the
RetroAchievements password and token) never leave the console.

Verified on a real Thor (2026-10-15): RetroArch, Dolphin, ARMSX2 configs are
readable by the adb shell. melonDS keeps settings in private storage.
"""

from __future__ import annotations

import json
import re

from .rules_base import finding

# --------------------------------------------------------------------------- specs
RA_KEYS = [
    "video_driver", "system_directory", "savefile_directory", "savestate_directory", "autosave_interval", "savestate_auto_save", "savestate_auto_load", "quit_press_twice",
    "cheevos_enable", "cheevos_hardcore_mode_enable",
    "input_enable_hotkey_btn", "input_enable_hotkey_axis", "input_menu_toggle_btn", "input_menu_toggle_axis",
    "input_menu_toggle_gamepad_combo", "input_exit_emulator_btn", "input_exit_emulator_axis", "input_quit_gamepad_combo",
    "input_save_state_btn", "input_save_state_axis", "input_load_state_btn", "input_load_state_axis",
    "input_hold_fast_forward_btn", "input_hold_fast_forward_axis", "input_toggle_fast_forward_btn", "input_toggle_fast_forward_axis",
]
DOLPHIN_MAIN_KEYS = ["GFXBackend", "EnableCheats", "AutoDiscChange", "FallbackRegion"]
DOLPHIN_GFX_KEYS = ["InternalResolution", "ShaderCompilationMode", "WaitForShadersBeforeStarting"]
ARMSX2_KEYS = ["renderer", "upscaleFloat", "customDriverId", "enableFastBoot"]

EMULATORS = [
    {"id": "retroarch", "name": "RetroArch", "packages": ["com.retroarch.aarch64", "com.retroarch"],
     "files": [{"id": "cfg", "format": "racfg", "keys": RA_KEYS,
                "paths": ["/sdcard/Android/data/{pkg}/files/retroarch.cfg", "/sdcard/RetroArch/retroarch.cfg"]}]},
    {"id": "dolphin", "name": "Dolphin", "packages": ["org.dolphinemu.dolphinemu"],
     "files": [{"id": "main", "format": "ini", "keys": DOLPHIN_MAIN_KEYS,
                "paths": ["/sdcard/Android/data/{pkg}/files/Config/Dolphin.ini", "/sdcard/dolphin-emu/Config/Dolphin.ini"]},
               {"id": "gfx", "format": "ini", "keys": DOLPHIN_GFX_KEYS,
                "paths": ["/sdcard/Android/data/{pkg}/files/Config/GFX.ini", "/sdcard/dolphin-emu/Config/GFX.ini"]}]},
    {"id": "armsx2", "name": "ARMSX2", "packages": ["com.armsx2"],
     "files": [{"id": "json", "format": "json", "keys": ARMSX2_KEYS,
                "paths": ["/sdcard/Android/data/{pkg}/files/armsx2-settings.json"]}]},
]

NOT_AUDITED = {
    "me.magnum.melonds": "Settings live in the app's private storage (not readable over adb without root).",
    "me.magnum.melonds.nightly": "Settings live in the app's private storage (not readable over adb without root).",
    "me.magnum.melondualds": "Settings live in the app's private storage (not readable over adb without root).",
    "org.azahar_emu.azahar": "Planned – config location not yet verified on a real Thor.",
    "org.ppsspp.ppsspp": "Planned – config location not yet verified on a real Thor.",
    "com.github.stenzek.duckstation": "Planned – config location not yet verified on a real Thor.",
    "xyz.aethersx2.android": "Planned – config location not yet verified on a real Thor.",
    "dev.eden.eden_emulator": "Planned – config location not yet verified on a real Thor.",
    "app.gamenative": "Planned (B-34) – container config location not yet verified on a real Thor. "
                      "The recommended setup is listed under Apps.",
}

_TOKEN = re.compile(r"^[A-Za-z0-9_]+$")


def scan_script() -> str:
    """Shell snippet appended to the collector: dump only whitelisted keys of each config file."""
    lines = []
    for emu in EMULATORS:
        for pkg in emu["packages"]:
            for f in emu["files"]:
                assert all(_TOKEN.match(k) for k in f["keys"])
                if f["format"] == "racfg":
                    filt = "grep -E '^(%s) = '" % "|".join(f["keys"])
                elif f["format"] == "ini":
                    filt = "grep -E '^\\[|^(%s) *= '" % "|".join(f["keys"])
                else:
                    filt = "head -c 65536"  # JSON: filtered by key after parsing
                paths = " ".join('"%s"' % p.format(pkg=pkg) for p in f["paths"])
                lines.append(
                    f'for f in {paths}; do if [ -r "$f" ]; then echo "###FILE|{pkg}|{f["id"]}|$f"; {filt} "$f"; echo; break; fi; done')
    return "\n".join(lines)


# --------------------------------------------------------------------------- parsing
def _parse_racfg(text: str, keys) -> dict:
    out = {}
    for line in text.splitlines():
        m = re.match(r'^([A-Za-z0-9_]+) = "(.*)"$', line.strip())
        if m and m.group(1) in keys:
            out[m.group(1)] = m.group(2)
    return out


def _parse_ini(text: str, keys) -> dict:
    out, section = {}, ""
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("[") and line.endswith("]"):
            section = line[1:-1]
            continue
        if "=" in line:
            k, v = (x.strip() for x in line.split("=", 1))
            if k in keys:
                out[f"{section}.{k}" if section else k] = v
                out.setdefault(k, v)
    return out


def _parse_json(text: str, keys) -> dict:
    try:
        data = json.loads(text.strip() or "{}")
    except ValueError:
        return {}
    g = data.get("global", data) if isinstance(data, dict) else {}
    return {k: g[k] for k in keys if isinstance(g, dict) and k in g}


PARSERS = {"racfg": _parse_racfg, "ini": _parse_ini, "json": _parse_json}


def parse(text: str) -> dict:
    """-> {pkg: {file_id: {"path": str, "values": dict}}}; first readable path wins."""
    specs = {(pkg, f["id"]): f for emu in EMULATORS for pkg in emu["packages"] for f in emu["files"]}
    out: dict = {}
    blocks = re.split(r"^###FILE\|", text or "", flags=re.M)
    for block in blocks[1:]:
        header, _, body = block.partition("\n")
        parts = header.split("|", 2)
        if len(parts) != 3 or (parts[0], parts[1]) not in specs:
            continue
        pkg, fid, path = parts
        spec = specs[(pkg, fid)]
        out.setdefault(pkg, {}).setdefault(fid, {"path": path, "values": PARSERS[spec["format"]](body, spec["keys"])})
    return out


# --------------------------------------------------------------------------- checks
def _bound(d: dict, *keys) -> bool:
    return any(d.get(k) not in (None, "", "nul") for k in keys)


def _norm_path(p: str) -> str:
    return re.sub(r"^/storage/emulated/0", "/sdcard", (p or "").rstrip("/")).lower()


def check_retroarch(v: dict, s: dict) -> list[dict]:
    F = lambda id, *a, **k: finding(f"emu_retroarch_{id}", "emulators", *a, source=k.pop("source", "junub"), **k)
    out = []
    vd = v.get("video_driver")
    if vd is not None:
        out.append(F("video", "RetroArch: Vulkan video driver", "pass" if vd == "vulkan" else "warn", "medium",
                     current=vd, recommended="vulkan",
                     why="Vulkan is the fastest driver on the Adreno 740 and is required for the modern slang shaders.",
                     how=["RetroArch → Settings → Video → Output → Video → vulkan", "Quit and relaunch RetroArch, then update the Slang shaders"]))
    hk = {
        "Hotkey enable (Select)": _bound(v, "input_enable_hotkey_btn", "input_enable_hotkey_axis"),
        "Quit (Select+Start)": _bound(v, "input_exit_emulator_btn", "input_exit_emulator_axis") or v.get("input_quit_gamepad_combo", "0") != "0",
        "Menu (Select+X)": _bound(v, "input_menu_toggle_btn", "input_menu_toggle_axis") or v.get("input_menu_toggle_gamepad_combo", "0") != "0",
        "Save state (Select+R1)": _bound(v, "input_save_state_btn", "input_save_state_axis"),
        "Load state (Select+L1)": _bound(v, "input_load_state_btn", "input_load_state_axis"),
        "Fast-forward (Select+R2)": _bound(v, "input_hold_fast_forward_btn", "input_hold_fast_forward_axis",
                                           "input_toggle_fast_forward_btn", "input_toggle_fast_forward_axis"),
    }
    if any(k in v for k in ("input_enable_hotkey_btn", "input_exit_emulator_btn", "input_quit_gamepad_combo")):
        missing = [k for k, ok in hk.items() if not ok]
        essential = hk["Hotkey enable (Select)"] and hk["Quit (Select+Start)"]
        out.append(F("hotkeys", "RetroArch: controller hotkeys", "pass" if not missing else "warn",
                     "medium" if not essential else "low",
                     current=f"{len(hk) - len(missing)}/{len(hk)} bound" + (f" · missing: {', '.join(missing)}" if missing else ""),
                     recommended="Select as hotkey enable + quit, menu, save/load state, fast-forward",
                     why="Without a quit hotkey you exit games with Android's Back/Home, which can skip writing the save (e.g. GBA progress lost).",
                     how=["Settings → Input → Hotkeys → Hotkey Enable → hold Select for 2 s",
                          "Bind: Start = quit, X = menu, R1/L1 = save/load state, R2 = fast-forward"]))
    hardcore = v.get("cheevos_enable") == "true" and v.get("cheevos_hardcore_mode_enable") == "true"
    if "savestate_auto_save" in v:
        auto = v.get("savestate_auto_save") == "true" and v.get("savestate_auto_load") == "true"
        if hardcore:
            out.append(F("autostate", "RetroArch: auto save/load state", "info",
                         current="Hardcore achievements on (save states disabled)",
                         recommended="Keep hardcore for achievements, or turn it off to use auto save states",
                         why="RetroAchievements hardcore mode disables save states, so auto save/load can't work. That's a choice, not an error."))
        else:
            out.append(F("autostate", "RetroArch: auto save/load state", "pass" if auto else "warn", "low",
                         current="On" if auto else "Off", recommended="On",
                         why="With auto save/load state, an accidental quit costs nothing: you resume exactly where you were.",
                         how=["Settings → Saving → Auto Save State: On, Auto Load State: On"]))
    ai = v.get("autosave_interval")
    if ai is not None:
        try:
            secs = int(ai)
        except ValueError:
            secs = None
        if secs is not None:
            out.append(F("sram", "RetroArch: in-game saves written regularly", "pass" if secs > 0 else "warn", "medium",
                         current=f"Every {secs} s" if secs > 0 else "Off (only on a clean exit)",
                         recommended="10 s (RetroArch's Android default)", source="ra_src",
                         why=("RetroArch keeps in-game saves in memory and writes them to disk on this timer. With it off, "
                              "a crash, or Android killing the app, loses every save since the game started."),
                         how=["Settings → Saving → SaveRAM Autosave Interval → 10 seconds"]))
    if v.get("quit_press_twice") == "true":
        out.append(F("confirmquit", "RetroArch: no quit confirmation", "warn", "low", current="Confirm Quit on",
                     recommended="Off", how=["Settings → Saving (or User Interface) → Confirm Quit → Off"],
                     why="With the quit hotkey and auto-save state, the confirmation is just an extra press."))
    sd = v.get("system_directory")
    if sd is not None:
        roots = [r["path"] for r in (s.get("library") or {}).get("roots", [])]
        expected = f"{roots[0]}/bios" if roots else None
        ok = expected and _norm_path(sd) == _norm_path(expected)
        out.append(F("bios", "RetroArch: BIOS folder", "pass" if ok else ("warn" if expected else "info"), "medium",
                     current=sd, recommended=expected or "roms/bios on your game card",
                     why="Keeping BIOS files in roms/bios means every emulator and frontend finds the same files.",
                     how=["Settings → Directory → System/BIOS → pick roms/bios → Use This Directory"]))
    return out


def check_dolphin(v: dict, s: dict) -> list[dict]:
    F = lambda id, *a, **k: finding(f"emu_dolphin_{id}", "emulators", *a, source=k.pop("source", "junub"), **k)
    out = []
    be = v.get("Core.GFXBackend") or v.get("GFXBackend")
    out.append(F("backend", "Dolphin: Vulkan backend", "pass" if be == "Vulkan" else "info", "low",
                 current=be or "default", recommended="Vulkan (switch per game if you see glitches)",
                 why="Vulkan is usually fastest on Adreno. If a game shows 'failed to submit command buffer', try OpenGL for that game."))
    ir = v.get("Settings.InternalResolution") or v.get("InternalResolution")
    try:
        irn = int(ir) if ir is not None else 1
    except ValueError:
        irn = 1
    out.append(F("resolution", "Dolphin: internal resolution", "pass" if irn >= 2 else "warn", "low",
                 current=f"{irn}× ({irn * 528}p)", recommended="2–3× (1080p–1584p)",
                 why="The 8 Gen 2 runs most GameCube/Wii games at 2–3× native. 1× looks blurry on the 1080p screen.",
                 how=["Dolphin → Settings → Graphics → Internal Resolution"]))
    # Values from Dolphin's ShaderCompilationMode enum (VideoCommon/VideoConfig.h), named as in the UI.
    sc = v.get("Settings.ShaderCompilationMode") or v.get("ShaderCompilationMode") or "0"
    modes = {
        "0": ("warn", "Specialized (default): stutters while shaders compile",
              "Each new effect compiles on the spot, so games hitch the first time it appears."),
        "1": ("info", "Exclusive ubershaders: smooth but GPU-heavy",
              "Exclusive mode runs ubershaders all the time. It never stutters, but it's the slowest mode on a phone GPU. "
              "If games drop frames at 2–3×, switch to Hybrid."),
        "2": ("pass", "Hybrid ubershaders",
              "Ubershaders cover only the moments a shader is compiling, then the fast specialized shader takes over."),
        "3": ("info", "Skip drawing: no stutter, but objects pop in",
              "Objects are skipped until their shader is ready. Smooth, but effects and models can briefly be missing."),
    }
    st, label, why = modes.get(sc, ("info", f"value {sc}", "Unknown mode."))
    out.append(F("shaders", "Dolphin: shader compilation", st, "low", current=label,
                 recommended="Hybrid ubershaders", why=why, source="dolphin_src",
                 how=["Dolphin → Settings → Graphics → Advanced → Shader Compilation Mode → Hybrid Ubershaders"]))
    adc = (v.get("Core.AutoDiscChange") or v.get("AutoDiscChange") or "False").lower() == "true"
    out.append(F("discchange", "Dolphin: automatic disc change", "pass" if adc else "warn", "low",
                 current="On" if adc else "Off", recommended="On",
                 why="Multi-disc games (e.g. Resident Evil 4, Tales of Symphonia) then swap discs without a menu trip.",
                 how=["Dolphin → Settings → Config → General → Change Discs Automatically"]))
    fr = v.get("Core.FallbackRegion") or v.get("FallbackRegion")
    regions = {"0": "NTSC-J", "1": "NTSC-U", "2": "PAL", "4": "NTSC-K"}
    out.append(F("region", "Dolphin: fallback region", "pass" if fr == "1" else "info", "low",
                 current=regions.get(fr, "default") if fr is not None else "default", recommended="NTSC-U (60 Hz)",
                 why="Homebrew and region-free titles then run at 60 Hz instead of 50 Hz PAL.",
                 how=["Dolphin → Settings → Config → General → Fallback Region → NTSC-U"]))
    return out


def check_armsx2(v: dict, s: dict) -> list[dict]:
    F = lambda id, *a, **k: finding(f"emu_armsx2_{id}", "emulators", *a, source=k.pop("source", "junub"), **k)
    out = []
    up = v.get("upscaleFloat")
    if isinstance(up, (int, float)):
        out.append(F("upscale", "ARMSX2: upscaling", "pass" if up >= 2 else "warn", "medium",
                     current=f"{up:g}× (≈{int(448 * up)}p)", recommended="2.5× (≈1080p)",
                     why="At 1× PS2 games render at ~480p and look soft on the 1080p top screen. The 8 Gen 2 handles 2–3× in most games.",
                     how=["ARMSX2 → Settings → Graphics → Upscale multiplier → 2.5×", "Drop to 2× for heavy games"]))
    r = v.get("renderer")
    if r is not None:
        out.append(F("renderer", "ARMSX2: hardware renderer", "warn" if str(r).lower() == "software" else "pass", "low",
                     current=str(r), recommended="Auto / Vulkan (OpenGL per game if glitches)",
                     why="The software renderer is accurate but far too slow for most games on a phone SoC."))
    if "customDriverId" in v:
        out.append(F("driver", "ARMSX2: GPU driver", "info", current=v["customDriverId"] or "System (Qualcomm) driver",
                     why="If a game shows graphical glitches, try a Turnip driver for that game; otherwise the system driver is fine."))
    return out


CHECKS = {"retroarch": check_retroarch, "dolphin": check_dolphin, "armsx2": check_armsx2}


def audit(snapshot: dict) -> list[dict]:
    """One entry per installed emulator we know about: audited (with findings) or not."""
    installed = {a["package"]: a for a in snapshot.get("apps") or []}
    configs = snapshot.get("emu_configs") or {}
    entries = []
    for emu in EMULATORS:
        for pkg in emu["packages"]:
            if pkg not in installed:
                continue
            files = configs.get(pkg) or {}
            values: dict = {}
            for f in files.values():
                values.update(f["values"])
            findings = CHECKS[emu["id"]](values, snapshot) if files else []
            entries.append({"package": pkg, "emulator": emu["id"], "name": emu["name"],
                            "version": installed[pkg].get("version_name"),
                            "files": [f["path"] for f in files.values()],
                            "status": "audited" if files else "no_config",
                            "reason": None if files else "No config file found yet – launch the emulator once so it creates one.",
                            "findings": findings})
    for pkg, reason in NOT_AUDITED.items():
        if pkg in installed:
            entries.append({"package": pkg, "emulator": None, "name": pkg, "version": installed[pkg].get("version_name"),
                            "files": [], "status": "not_audited", "reason": reason, "findings": []})
    return entries
