"""Storage analyser (backlog B-12): where the space goes, and what can safely be reclaimed.

One extra section in the scan script measures folders with `du` (read-only). Verified on a real
Thor (2026-10-16): the adb shell can size /sdcard/*, Android/data/*, Android/media/* and
Android/obb/*, and list /sdcard/Download. Nothing here deletes anything; the app only explains
how to clean up.
"""

from __future__ import annotations

import posixpath
from collections import defaultdict

from .catalog import APPS
from .rules_base import finding

# Cache-like folders outside Android/data/<pkg>/cache. Paths are relative to /sdcard.
EXTRA_CACHES = {
    "RetroArch/downloads/core_backups": "RetroArch core backups (kept after each core update)",
    "Android/data/com.armsx2/files/cache": "ARMSX2 cache",
    "Android/data/xyz.aethersx2.android/files/cache": "NetherSX2 cache",
    "Android/data/org.dolphinemu.dolphinemu/files/Cache": "Dolphin shader cache",
}
ARCHIVE_EXTS = {"zip", "7z", "rar"}

# Rough lossless-compression savings (low, high) as a share of the original size. Real results
# vary per game; the UI labels these as estimates.
COMPRESSION = [
    ({"psx", "ps2", "segacd", "saturn", "dreamcast", "pcenginecd", "3do"}, {"iso", "bin", "img", "gdi", "cdi"}, ".chd", (0.2, 0.5)),
    ({"gc", "ngc", "wii"}, {"iso", "gcm", "wbfs"}, ".rvz", (0.3, 0.7)),
    ({"nds"}, {"nds"}, ".zip", (0.2, 0.5)),
    ({"n3ds", "3ds"}, {"3ds", "cci", "cxi"}, ".zcci", (0.1, 0.4)),
]

SCAN_SECTION = r"""
s storage
echo "#TOP"
du -sk /sdcard/* 2>/dev/null
for v in /storage/*; do
  case "$v" in /storage/emulated|/storage/self) continue;; esac
  du -sk "$v"/* 2>/dev/null
done
echo "#DATA"; du -sk /sdcard/Android/data/* 2>/dev/null
echo "#MEDIA"; du -sk /sdcard/Android/media/* 2>/dev/null
echo "#OBB"; du -sk /sdcard/Android/obb/* 2>/dev/null
echo "#CACHE"; du -sk /sdcard/Android/data/*/cache @@EXTRA@@ 2>/dev/null
echo "#DOWNLOAD"; find /sdcard/Download -maxdepth 1 -type f -exec stat -c '%s|%Y|%n' {} + 2>/dev/null
echo "#PACKAGES"; pm list packages 2>/dev/null
"""


def scan_section() -> str:
    extra = " ".join(f'"/sdcard/{p}"' for p in EXTRA_CACHES)
    return SCAN_SECTION.replace("@@EXTRA@@", extra)


def _norm(path: str) -> str:
    return path.replace("/storage/emulated/0/", "/sdcard/").rstrip("/")


def parse(text: str) -> dict:
    out: dict = {"top": [], "data": [], "media": [], "obb": [], "cache": [], "downloads": [], "packages": []}
    part = None
    for line in (text or "").splitlines():
        line = line.rstrip()
        if line.startswith("#") and line[1:].lower() in ("top", "data", "media", "obb", "cache", "download", "packages"):
            part = {"download": "downloads"}.get(line[1:].lower(), line[1:].lower())
            continue
        if not line or part is None:
            continue
        if part == "packages":
            if line.startswith("package:"):
                out["packages"].append(line[8:].strip())
        elif part == "downloads":
            size, mtime, path = (line.split("|", 2) + ["", ""])[:3]
            if size.isdigit() and path:
                out["downloads"].append({"name": posixpath.basename(path), "bytes": int(size),
                                         "mtime": int(mtime) if mtime.isdigit() else None})
        else:
            kb, _, path = line.partition("\t")
            if kb.strip().isdigit() and path:
                out[part].append({"path": _norm(path.strip()), "bytes": int(kb) * 1024})
    for k in ("top", "data", "media", "obb", "cache"):
        out[k].sort(key=lambda r: -r["bytes"])
    out["downloads"].sort(key=lambda r: -r["bytes"])
    return out


def _gb(n: int) -> str:
    return f"{n / 1073741824:.1f} GB" if n >= 1073741824 else f"{n / 1048576:.0f} MB"


def _pkg(path: str) -> str:
    """'/sdcard/Android/data/com.armsx2/cache' -> 'com.armsx2'."""
    parts = path.split("/")
    i = parts.index("Android") if "Android" in parts else -1
    return parts[i + 2] if i >= 0 and len(parts) > i + 2 else ""


def report(s: dict) -> dict:
    """Everything the Storage page shows. Sizes in bytes."""
    st = s.get("storage_usage") or {}
    if not st.get("top"):
        return {"available": False}
    installed = set(st.get("packages") or []) or {a["package"] for a in s.get("apps") or []}
    lib_stems = {posixpath.splitext(posixpath.basename(f["rel"]))[0].lower()
                 for f in (s.get("library") or {}).get("files") or []}

    apps: dict[str, dict] = defaultdict(lambda: {"data": 0, "media": 0, "obb": 0, "cache": 0})
    for kind in ("data", "media", "obb"):
        for r in st.get(kind) or []:
            apps[_pkg(r["path"])][kind] += r["bytes"]
    caches = []
    for r in st.get("cache") or []:
        rel = r["path"].removeprefix("/sdcard/")
        pkg = _pkg(r["path"])
        if r["path"].endswith("/cache") and rel.count("/") == 3:
            apps[pkg]["cache"] += r["bytes"]
            label = f'{APPS.get(pkg, {}).get("name", pkg)} cache'
        else:
            label = EXTRA_CACHES.get(rel, rel)
        caches.append({"path": r["path"], "label": label, "package": pkg or None, "bytes": r["bytes"]})
    caches.sort(key=lambda r: -r["bytes"])

    app_rows = []
    for pkg, v in apps.items():
        if not pkg:
            continue
        total = v["data"] + v["media"] + v["obb"]
        app_rows.append({"package": pkg, "name": APPS.get(pkg, {}).get("name"), "installed": pkg in installed,
                         "bytes": total, **v})
    app_rows.sort(key=lambda r: -r["bytes"])
    leftovers = [r for r in app_rows if not r["installed"] and r["bytes"] >= 1048576]

    downloads = []
    for d in st.get("downloads") or []:
        stem, ext = posixpath.splitext(d["name"])
        ext = ext.lower().lstrip(".")
        kind = ("installer" if ext in ("apk", "xapk", "apks") else
                "extracted" if ext in ARCHIVE_EXTS and stem.lower() in lib_stems else
                "archive" if ext in ARCHIVE_EXTS else "other")
        downloads.append({**d, "kind": kind})

    compress = []
    by_sys_ext: dict[tuple, int] = defaultdict(int)
    for f in (s.get("library") or {}).get("files") or []:
        parts = f["rel"].split("/")
        nested_bios = any(x.lower() in ("bios", "__macosx") for x in parts[1:-1])
        if len(parts) > 1 and not nested_bios and not parts[-1].startswith("._"):
            by_sys_ext[(parts[0].lower(), posixpath.splitext(parts[-1])[1].lower().lstrip("."))] += f["size"]
    for systems, exts, target, (lo, hi) in COMPRESSION:
        for sysname in sorted(systems):
            size = sum(b for (sy, e), b in by_sys_ext.items() if sy == sysname and e in exts)
            if size:
                compress.append({"system": sysname, "target": target, "bytes": size,
                                 "save_low": int(size * lo), "save_high": int(size * hi)})

    return {"available": True, "top": st["top"][:15], "apps": app_rows[:25], "leftovers": leftovers,
            "caches": [c for c in caches if c["bytes"] >= 1048576], "downloads": downloads, "compress": compress}


def check(s: dict) -> list[dict]:
    rep = report(s)
    if not rep.get("available"):
        return []
    out = []
    F = lambda id, *a, **k: out.append(finding(f"storage_{id}", "health", *a, **k))

    dl = [d for d in rep["downloads"] if d["kind"] in ("installer", "extracted")]
    dl_bytes = sum(d["bytes"] for d in dl)
    if dl_bytes >= 100 * 1048576:
        n_apk = sum(1 for d in dl if d["kind"] == "installer")
        n_ext = len(dl) - n_apk
        F("downloads", "Download folder holds no leftovers", "info",
          current=f"{_gb(dl_bytes)}: {n_apk} installer{'s' if n_apk != 1 else ''}"
                  + (f", {n_ext} archive{'s' if n_ext != 1 else ''} already in your library" if n_ext else ""),
          recommended="Delete installers once the app is installed",
          why=("APK installers aren't needed after installing (Obtainium keeps apps updated), and these game archives "
               "are already extracted in your ROMs folder."),
          how=["Files app or Solid Explorer → Download → delete the files listed here"],
          details=[f"{d['name']} ({_gb(d['bytes'])})" + (" – already extracted" if d["kind"] == "extracted" else "") for d in dl])

    if rep["leftovers"]:
        total = sum(r["bytes"] for r in rep["leftovers"])
        F("leftovers", "No data left behind by uninstalled apps", "info",
          current=f"{len(rep['leftovers'])} folder{'s' if len(rep['leftovers']) > 1 else ''} ({_gb(total)})",
          recommended="Delete after checking nothing in them is needed",
          why=("Uninstalling an app from a PC or after a fork switch (yuzu → Eden, Citra → Azahar) can leave its folders in "
               "Android/data, media or obb. Check for saves before deleting: back them up or move them to the new emulator."),
          how=["Back up first (Backups page)", "File manager → Android/data (or media, obb) → delete the folder"],
          details=[f"{r['package']} ({_gb(r['bytes'])})" for r in rep["leftovers"]])

    cache_bytes = sum(c["bytes"] for c in rep["caches"])
    if cache_bytes >= 50 * 1048576:
        F("caches", "Caches are a reasonable size", "info",
          current=f"{_gb(cache_bytes)} in {len(rep['caches'])} caches", recommended="Clear the big ones if space is short",
          why=("Caches rebuild themselves. Clearing a shader cache costs a little stutter the first time each effect "
               "appears again, so only clear when you need the space or after a driver change."),
          how=["Settings → Apps → <app> → Storage & cache → Clear cache"],
          details=[f"{c['label']} ({_gb(c['bytes'])})" for c in rep["caches"]])

    if rep["compress"]:
        lo = sum(c["save_low"] for c in rep["compress"])
        hi = sum(c["save_high"] for c in rep["compress"])
        if hi >= 100 * 1048576:
            F("compress", "Games are stored compressed", "info",
              current=f"About {_gb(lo)} – {_gb(hi)} could be saved (rough estimate)",
              recommended="CHD for discs, RVZ for GameCube/Wii, ZIP for DS, ZCCI for 3DS",
              why="These formats are lossless and supported by the recommended emulators; savings vary per game.",
              how=["PS1/PS2/Dreamcast: chdman on the PC or CHDroid on the Thor", "GameCube/Wii: Dolphin → Convert File → RVZ",
                   "DS: zip each .nds (melonDS/WatermelonDS read zips)"],
              source="pack",
              details=[f"{c['system']}: {_gb(c['bytes'])} → {c['target']} saves ≈ {_gb(c['save_low'])}–{_gb(c['save_high'])}"
                       for c in rep["compress"]])
    return out
