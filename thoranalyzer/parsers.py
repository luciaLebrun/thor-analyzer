"""Turn raw command output into a structured device snapshot.

Every parser is defensive: a missing or malformed section yields empty
values instead of an exception, because vendor builds differ and some
commands are blocked on some firmware versions.
"""

from __future__ import annotations

import posixpath
import re
from collections import Counter, defaultdict

from . import emuconfig
from . import storage as storage_usage

# Side files that live next to games but are not games themselves.
# Saves and save states that emulators keep next to the ROM (melonDS .sav/.ml1, RetroArch .srm...).
SAVE_EXTS = {"sav", "srm", "dsv", "mcr", "mcd", "eep", "fla", "sra", "rtc", "state"} | {f"ml{i}" for i in range(10)}
AUX_EXTS = {"cue", "m3u", "txt", "xml", "nfo", "jpg", "jpeg", "png", "cfg", "ini", "dat", "sbi", "bak"} | SAVE_EXTS
# Created by macOS / Windows when copying or zipping; never games.
JUNK_NAMES = {".ds_store", "thumbs.db", "desktop.ini"}


def is_junk(parts: list[str]) -> bool:
    return any(p == "__MACOSX" for p in parts) or parts[-1].startswith("._") or parts[-1].lower() in JUNK_NAMES

PROP_RE = re.compile(r"^\[(.+?)\]: \[(.*)\]$")
VERSION4_RE = re.compile(r"\d+\.\d+\.\d+\.\d+")

SOC_NAMES = {
    "SM8550": "Snapdragon 8 Gen 2",
    "SM8250": "Snapdragon 865",
    "SM8650": "Snapdragon 8 Gen 3",
    "SM8475": "Snapdragon 8+ Gen 1",
}
PLATFORM_SOC = {"kalama": "SM8550", "kona": "SM8250", "pineapple": "SM8650", "taro": "SM8475"}
# AYN uses Qualcomm's embedded/IoT SKUs: a real Thor reports ro.soc.model=QCS8550.
QCS_TO_SM = {"QCS8550": "SM8550", "QCS8250": "SM8250", "QCS8650": "SM8650"}


def normalize_soc(props: dict[str, str]) -> tuple[str, str]:
    """Return (SM-equivalent model used for logic, raw model as reported)."""
    raw = props.get("ro.soc.model", "")
    sm = QCS_TO_SM.get(raw, raw) or PLATFORM_SOC.get(props.get("ro.board.platform", ""), "")
    return sm, raw or sm

BATTERY_STATUS = {1: "Unknown", 2: "Charging", 3: "Discharging", 4: "Not charging", 5: "Full"}
BATTERY_HEALTH = {1: "Unknown", 2: "Good", 3: "Overheat", 4: "Dead", 5: "Over voltage", 6: "Failure", 7: "Cold"}
THERMAL_TYPES = {0: "CPU", 1: "GPU", 2: "Battery", 3: "Skin", 4: "USB port", 5: "Power amp", 9: "NPU"}
THERMAL_STATUS = {0: "None", 1: "Light", 2: "Moderate", 3: "Severe", 4: "Critical", 5: "Emergency", 6: "Shutdown"}


def parse_getprop(text: str) -> dict[str, str]:
    props = {}
    for line in (text or "").splitlines():
        m = PROP_RE.match(line.strip())
        if m:
            props[m.group(1)] = m.group(2)
    return props


def parse_settings(text: str) -> dict[str, str]:
    out = {}
    for line in (text or "").splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            out[k.strip()] = v.strip()
    return out


def parse_kv_colon(text: str) -> dict[str, str]:
    out = {}
    for line in (text or "").splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            out[k.strip()] = v.strip()
    return out


def _int(v, default=None):
    try:
        return int(str(v).strip())
    except (TypeError, ValueError):
        return default


def _float(v, default=None):
    try:
        return float(str(v).strip())
    except (TypeError, ValueError):
        return default


FIRMWARE_PROPS = ("ro.fota.version",)  # verified on a Thor (v1.0.0.377)
BUILD_DATE_RE = re.compile(r"_(20\d{2})(\d{2})(\d{2})_")


def find_firmware_version(props: dict[str, str]) -> tuple[str | None, str | None]:
    """AYN stores its OTA version in a vendor prop.

    Thor: ro.fota.version (verified). Odin 2: ro.build.odin2.ota.version.
    Fallback: any `*ota.version*` prop, then build ids containing a four-part
    version like 1.0.0.377 (ro.build.display.id = Thor_V1.0.0.377_20260206_...).
    """
    for key in FIRMWARE_PROPS:
        m = VERSION4_RE.search(props.get(key, ""))
        if m:
            return m.group(0), key
    ordered = sorted(props, key=lambda k: (0 if "ota" in k and "version" in k else
                                           1 if k.startswith("ro.vendor.retro") else
                                           2 if k == "ro.build.display.id" else 3))
    for key in ordered:
        if key.startswith("ro.") and ("ota" in key or "retro" in key or key in (
                "ro.build.display.id", "ro.build.version.incremental", "ro.vendor.build.display.id")):
            m = VERSION4_RE.search(props[key])
            if m:
                return m.group(0), key
    return None, None


def parse_identity(props: dict[str, str], uname: str = "") -> dict:
    fw, fw_key = find_firmware_version(props)
    return {
        "manufacturer": props.get("ro.product.manufacturer") or props.get("ro.product.vendor.manufacturer", ""),
        "brand": props.get("ro.product.brand", ""),
        "model": props.get("ro.product.model") or props.get("ro.product.vendor.model", ""),
        "device": props.get("ro.product.device", ""),
        "product": props.get("ro.product.name", ""),
        "vendor_name": props.get("ro.vendor.retro.name", ""),
        "android": props.get("ro.build.version.release", ""),
        "sdk": _int(props.get("ro.build.version.sdk")),
        "security_patch": props.get("ro.build.version.security_patch", ""),
        "build_id": props.get("ro.build.id", ""),
        "display_id": props.get("ro.build.display.id", ""),
        "incremental": props.get("ro.build.version.incremental", ""),
        "fingerprint": props.get("ro.build.fingerprint", ""),
        "build_type": props.get("ro.build.type", ""),
        "build_date_utc": _int(props.get("ro.build.date.utc")),
        "firmware_version": fw,
        "firmware_date": "-".join(BUILD_DATE_RE.search(props.get("ro.build.display.id", "")).groups())
        if BUILD_DATE_RE.search(props.get("ro.build.display.id", "")) else None,
        "firmware_prop": fw_key,
        "kernel": uname.strip(),
        "serialno": props.get("ro.serialno", ""),
    }


def ram_tier_gb(mem_total_kb: int | None) -> int | None:
    """MemTotal is always below the marketing size (kernel reservations)."""
    if not mem_total_kb:
        return None
    gib = mem_total_kb / 1024 / 1024
    for tier in (4, 6, 8, 12, 16, 24):
        if gib <= tier * 1.02:
            return tier
    return round(gib)


def storage_tier_gb(total_kb: int | None) -> int | None:
    if not total_kb:
        return None
    gb = total_kb * 1024 / 1e9
    for tier in (64, 128, 256, 512, 1024, 2048):
        if gb <= tier * 1.02:
            return tier
    return round(gb)


def guess_variant(soc_model: str, ram_gb: int | None, storage_gb: int | None) -> str | None:
    if soc_model == "SM8250":
        return "Lite"
    if soc_model != "SM8550":
        return None
    if ram_gb == 16:
        return "Max"
    if ram_gb == 12:
        return "Pro"
    if ram_gb == 8:
        return "Base"
    return None


def parse_cpufreq(text: str) -> list[dict]:
    clusters = []
    for line in (text or "").splitlines():
        parts = line.split("|")
        if len(parts) < 5 or not parts[0].startswith("policy"):
            continue
        maxf, cap, cur = _int(parts[3]), _int(parts[4]), _int(parts[5]) if len(parts) > 5 else None
        clusters.append({
            "policy": parts[0],
            "cpus": parts[1].strip(),
            "governor": parts[2].strip(),
            "max_mhz": round(maxf / 1000) if maxf else None,
            "cap_mhz": round(cap / 1000) if cap else None,
            "cur_mhz": round(cur / 1000) if cur else None,
        })
    return clusters


def parse_gpu(text: str) -> dict:
    # "GLES: Qualcomm, Adreno (TM) 740, OpenGL ES 3.2 V@0676.42 (GIT@...) (Date:...)"
    line = (text or "").strip().splitlines()[0] if (text or "").strip() else ""
    if not line.startswith("GLES"):
        return {}
    body = line.split(":", 1)[1].strip()
    parts = [p.strip() for p in body.split(",", 2)]
    driver = re.search(r"V@([\d.]+)", body)
    return {
        "vendor": parts[0] if parts else "",
        "renderer": parts[1] if len(parts) > 1 else "",
        "gl_version": parts[2] if len(parts) > 2 else "",
        "driver": driver.group(1) if driver else "",
    }


def _display_role(res) -> str | None:
    """Thor panels: 1080x1920 top (6"), 1080x1240 bottom (3.92"). System names are generic."""
    if not res:
        return None
    dims = {int(res.group(1)), int(res.group(2))}
    return "top" if dims == {1080, 1920} else "bottom" if dims == {1080, 1240} else None


def parse_displays(text: str) -> list[dict]:
    displays, seen = [], set()
    for line in (text or "").splitlines():
        if "DisplayDeviceInfo{" not in line:
            continue
        name = re.search(r'DisplayDeviceInfo\{"([^"]*)"', line)
        uid = re.search(r'uniqueId="([^"]*)"', line)
        key = uid.group(1) if uid else line
        if key in seen:
            continue
        seen.add(key)
        res = re.search(r"(\d+) x (\d+)", line)
        fps_list = sorted({round(float(f)) for f in re.findall(r"fps=([\d.]+)", line)})
        render = re.search(r"renderFrameRate ([\d.]+)", line)
        mode = re.search(r"modeId (\d+)", line)
        current_fps = None
        if render:
            current_fps = round(float(render.group(1)))
        elif mode:
            m = re.search(r"\{id=%s, [^}]*?fps=([\d.]+)" % mode.group(1), line)
            current_fps = round(float(m.group(1))) if m else None
        dtype = re.search(r"type (\w+)", line)
        state = re.search(r"state (\w+)", line)
        density = re.search(r"density (\d+)", line)
        displays.append({
            "name": name.group(1) if name else "Display",
            "unique_id": uid.group(1) if uid else "",
            "width": int(res.group(1)) if res else None,
            "height": int(res.group(2)) if res else None,
            "fps": current_fps,
            "supported_fps": fps_list,
            "type": dtype.group(1) if dtype else "",
            "density": int(density.group(1)) if density else None,
            "state": state.group(1) if state else "",
            "role": _display_role(res),
        })
    return displays


def parse_df(text: str) -> list[dict]:
    rows = []
    for line in (text or "").splitlines()[1:]:
        parts = line.split()
        if len(parts) < 6:
            continue
        total, used, avail = _int(parts[1]), _int(parts[2]), _int(parts[3])
        if total is None:
            continue
        rows.append({"fs": parts[0], "total_kb": total, "used_kb": used, "avail_kb": avail, "mount": parts[-1]})
    return rows


def parse_volumes(text: str) -> list[dict]:
    vols = []
    for line in (text or "").splitlines():
        parts = line.split()
        if len(parts) >= 3:
            vols.append({"id": parts[0], "state": parts[1], "uuid": None if parts[2] == "null" else parts[2]})
    return vols


def parse_storage(df_text: str, volumes_text: str) -> dict:
    rows = parse_df(df_text)
    data = next((r for r in rows if r["mount"] == "/data"), None)
    externals = []
    for r in rows:
        m = re.match(r"^/(?:storage|mnt/media_rw)/([0-9A-Fa-f]{4}-[0-9A-Fa-f]{4})$", r["mount"])
        if m and not any(e["uuid"] == m.group(1) for e in externals):
            externals.append({**r, "uuid": m.group(1)})
    vols = parse_volumes(volumes_text)
    sd_mounted = any(v["id"].startswith("public") and v["state"] == "mounted" for v in vols) or bool(externals)
    return {
        "data": data,
        "data_tier_gb": storage_tier_gb(data["total_kb"]) if data else None,
        "external": externals,
        "volumes": vols,
        "sd_card": sd_mounted,
    }


def parse_battery(dumpsys: str, sysfs: str) -> dict:
    kv = parse_kv_colon(dumpsys)
    fs = parse_settings(sysfs)
    status, health = _int(kv.get("status")), _int(kv.get("health"))
    temp = _int(kv.get("temperature"))
    full, design = _int(fs.get("charge_full")), _int(fs.get("charge_full_design"))
    plugged = [src for src in ("AC", "USB", "Wireless", "Dock") if kv.get(f"{src} powered") == "true"]
    return {
        "level": _int(kv.get("level")),
        "status": BATTERY_STATUS.get(status, "Unknown") if status else None,
        "health": BATTERY_HEALTH.get(health, "Unknown") if health else None,
        "temperature_c": temp / 10 if temp is not None else None,
        "voltage_mv": _int(kv.get("voltage")),
        "technology": kv.get("technology"),
        "plugged": plugged,
        "cycle_count": _int(fs.get("cycle_count")) or None,
        # Some gauges never learn wear: full == design and 0 cycles are placeholders (seen on a real Thor).
        "soh_pct": round(full * 100 / design) if full and design and not (full == design and not _int(fs.get("cycle_count"))) else None,
        "wear_tracked": bool(full and design and (full != design or _int(fs.get("cycle_count")))),
    }


def parse_thermal(text: str) -> dict:
    status = None
    temps, seen = [], set()
    for line in (text or "").splitlines():
        m = re.search(r"Thermal Status:\s*(\d+)", line)
        if m and status is None:
            status = int(m.group(1))
            continue
        m = re.search(r"Temperature\{mValue=([-\d.]+), mType=(-?\d+), mName=([^,]+), mStatus=(\d+)", line)
        if m and m.group(3) not in seen:
            seen.add(m.group(3))
            temps.append({
                "name": m.group(3),
                "type": THERMAL_TYPES.get(int(m.group(2)), f"type {m.group(2)}"),
                "value": round(float(m.group(1)), 1),
                "status": int(m.group(4)),
            })
    return {"status": status, "status_label": THERMAL_STATUS.get(status) if status is not None else None, "temps": temps}


# Kernel thermal zones, used when the thermal HAL reports nothing (seen on a real
# Thor: "HAL Ready: false"). type prefix -> group label. Unlisted zones are ignored.
ZONE_GROUPS = [("cpu", "CPU"), ("gpuss", "GPU"), ("ddr", "Memory"), ("battery", "Battery"),
               ("skin", "Skin"), ("xo-therm", "Board"), ("usb-therm", "USB port"), ("sys-therm", "Board")]


def parse_thermal_zones(text: str) -> list[dict]:
    """Max temperature per group from `type|millidegrees` lines."""
    groups: dict[str, dict] = {}
    for line in (text or "").splitlines():
        name, _, raw = line.partition("|")
        v = _int(raw)
        if v is None:
            continue
        c = v / 1000 if abs(v) >= 1000 else float(v)
        if not -20 <= c <= 130:  # absent sensors read -40.96 °C or garbage
            continue
        label = next((g for prefix, g in ZONE_GROUPS if name.lower().startswith(prefix)), None)
        if not label:
            continue
        cur = groups.get(label)
        if not cur or c > cur["value"]:
            groups[label] = {"name": name, "type": label, "value": round(c, 1), "status": 0}
    order = [g for _, g in ZONE_GROUPS]
    return sorted(groups.values(), key=lambda t: order.index(t["type"]))


def parse_package_list(text: str) -> list[dict]:
    pkgs = []
    for line in (text or "").splitlines():
        line = line.strip()
        if not line.startswith("package:"):
            continue
        parts = line[len("package:"):].split()
        if not parts:
            continue
        installer = None
        for p in parts[1:]:
            if p.startswith("installer="):
                installer = p.split("=", 1)[1]
                installer = None if installer == "null" else installer
        pkgs.append({"package": parts[0], "installer": installer})
    return pkgs


def parse_package_details(text: str) -> dict[str, dict]:
    details: dict[str, dict] = {}
    current = None
    for line in (text or "").splitlines():
        m = re.match(r"^  Package \[([^\]]+)\]", line)
        if m:
            name = m.group(1)
            # Updated system apps appear twice; keep the first (active) entry.
            current = None if name in details else details.setdefault(name, {})
            continue
        if current is None:
            continue
        s = line.strip()
        for key, field in (("versionName=", "version_name"), ("firstInstallTime=", "first_install"),
                           ("lastUpdateTime=", "last_update"), ("installerPackageName=", "installer")):
            if s.startswith(key) and field not in current:
                current[field] = s[len(key):].strip()
        m = re.match(r"versionCode=(\d+)", s)
        if m and "version_code" not in current:
            current["version_code"] = int(m.group(1))
    return details


def parse_home(text: str) -> str | None:
    line = (text or "").strip().splitlines()[-1].strip() if (text or "").strip() else ""
    if "/" in line and not line.startswith("No activity"):
        return line.split("/")[0]
    return None


def parse_lockscreen(text: str) -> bool | None:
    t = (text or "").strip().lower()
    if t.startswith("true"):
        return True
    if t.startswith("false"):
        return False
    return None


def parse_roms(text: str) -> dict:
    """Group the ROM tree by system folder (ES-DE naming: nds, n3ds, ps2...).

    Also keeps the flat file list (relative path + size) for the hygiene checks.
    Junk files and BIOS folders nested inside a system folder are listed but never counted as games.
    """
    roots: list[dict] = []
    files: list[dict] = []
    systems: dict[str, dict] = defaultdict(lambda: {"files": 0, "games": 0, "bytes": 0, "exts": Counter(), "samples": []})
    bios_files: list[str] = []
    root = None
    for line in (text or "").splitlines():
        if line.startswith("ROOT|"):
            root = {"path": line[5:], "files": 0, "bytes": 0}
            roots.append(root)
            continue
        if not line.startswith("F|") or root is None:
            continue
        _, size, path = line.split("|", 2)
        size = _int(size, 0)
        rel = posixpath.relpath(path, root["path"])
        parts = rel.split("/")
        fname = parts[-1]
        if fname.lower() in ("systeminfo.txt", ".nomedia"):
            continue
        files.append({"root": len(roots) - 1, "rel": rel, "size": size})
        # Junk, and BIOS dumps nested in a system folder (roms/ps2/Bios/…), are left to the hygiene check:
        # counting them would show BIOS .bin files as PS2 disc images.
        if is_junk(parts) or (len(parts) > 2 and parts[0].lower() != "bios"
                              and any(x.lower() == "bios" for x in parts[1:-1])):
            continue
        root["files"] += 1
        root["bytes"] += size
        if len(parts) == 1:
            continue  # loose file at the root of ROMs/
        system = parts[0].lower()
        if system == "bios":
            bios_files.append("/".join(parts[1:]))
        sysd = systems[system]
        sysd["files"] += 1
        sysd["bytes"] += size
        ext = posixpath.splitext(fname)[1].lower().lstrip(".") or "(none)"
        sysd["exts"][ext] += 1
        if system != "bios" and ext not in AUX_EXTS:
            sysd["games"] += 1
        if len(sysd["samples"]) < 5:
            sysd["samples"].append(fname)
    return {
        "roots": roots,
        "systems": {k: {**v, "exts": dict(v["exts"].most_common())} for k, v in sorted(systems.items())},
        "bios_files": bios_files,
        "files": files,
    }


def parse_ayn_hw(text: str) -> dict:
    """Fan PWM + GPU clock floor: readable proof that AYN's fan/performance modes took effect."""
    kv = parse_settings(text)
    speed, duty, period = _int(kv.get("fan_speed")), _int(kv.get("fan_duty")), _int(kv.get("fan_period"))
    return {
        "fan_rpm": speed,
        "fan_duty_pct": round(duty * 100 / period) if duty is not None and period else None,
        "fan_on": kv.get("fan_state") == "1" if kv.get("fan_state") else None,
        "gpu_min_mhz": _int(kv.get("gpu_min_mhz")),
        "gpu_max_mhz": _int(kv.get("gpu_max_mhz")),
        "perf_prop": kv.get("perf_prop") or None,
        "charge_limit_kernel": _int(kv.get("charge_limit_kernel")),
    }


def _thermal_with_fallback(raw: dict[str, str]) -> dict:
    t = parse_thermal(raw.get("thermal", ""))
    t["source"] = "Android thermal service"
    if not t["temps"]:
        zones = parse_thermal_zones(raw.get("thermal_zones", ""))
        if zones:
            t["temps"], t["source"] = zones, "Kernel thermal zones (hottest sensor per group)"
    return t


def parse_all(raw: dict[str, str]) -> dict:
    """Build the full snapshot from the raw sections returned by the collector."""
    props = parse_getprop(raw.get("props", ""))
    meminfo = parse_kv_colon(raw.get("meminfo", ""))
    mem_kb = _int((meminfo.get("MemTotal") or "").split(" ")[0])
    soc_model, soc_raw = normalize_soc(props)
    storage = parse_storage(raw.get("df", ""), raw.get("volumes", ""))
    ram_gb = ram_tier_gb(mem_kb)

    installed = parse_package_list(raw.get("packages_3p", ""))
    details = parse_package_details(raw.get("package_details", ""))
    apps = []
    for p in installed:
        d = details.get(p["package"], {})
        apps.append({**d, **p, "installer": p["installer"] or d.get("installer")})
    apps.sort(key=lambda a: a["package"])
    uptime = _float((raw.get("uptime") or "").split(" ")[0])

    return {
        "identity": parse_identity(props, raw.get("uname", "")),
        "hardware": {
            "soc_model": soc_model,
            "soc_name": SOC_NAMES.get(soc_model, soc_raw or "Unknown"),
            "soc_raw": soc_raw,
            "platform": props.get("ro.board.platform", ""),
            "ram_kb": mem_kb,
            "ram_gb": ram_gb,
            "variant": guess_variant(soc_model, ram_gb, storage.get("data_tier_gb")),
            "cpu": parse_cpufreq(raw.get("cpufreq", "")),
            "gpu": parse_gpu(raw.get("gpu", "")),
        },
        "displays": parse_displays(raw.get("displays", "")),
        "storage": storage,
        "battery": parse_battery(raw.get("battery", ""), raw.get("battery_sysfs", "")),
        "thermal": _thermal_with_fallback(raw),
        "settings": {
            "system": parse_settings(raw.get("settings_system", "")),
            "secure": parse_settings(raw.get("settings_secure", "")),
            "global": parse_settings(raw.get("settings_global", "")),
        },
        "props": props,
        "apps": apps,
        "disabled_packages": [p["package"] for p in parse_package_list(raw.get("packages_disabled", ""))],
        "system_package_count": _int((raw.get("packages_system_count") or "").strip()),
        "home": parse_home(raw.get("home", "")),
        "lockscreen_disabled": parse_lockscreen(raw.get("lockscreen", "")),
        "library": parse_roms(raw.get("roms", "")),
        "ayn_hw": parse_ayn_hw(raw.get("ayn_hw", "")),
        "emu_configs": emuconfig.parse(raw.get("emu_configs", "")),
        "storage_usage": storage_usage.parse(raw.get("storage", "")),
        "uptime_s": int(uptime) if uptime else None,
    }
