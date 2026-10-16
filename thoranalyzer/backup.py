"""Save backup and restore (backlog B-09).

Backup: the console streams one tar of every save location over `adb exec-out`; the PC
gzips it into <backup dir>/<device>/<timestamp>.tar.gz with a JSON manifest beside it.
The backup dir can be any folder, including a mounted NAS share.

Restore: selected sources are pushed back and written **in place** (`cat > file`), so an
existing save keeps its owner (the emulator's uid). A file adb creates from scratch is owned
by `shell` instead (verified on a real Thor, 2026-10-16), which is why restore only targets
installed apps and always takes a safety backup first. Emulators must be closed.

Device paths are stored without the leading slash ("sdcard/RetroArch/saves/...").
Scripts prefix them with $R (empty on a real device; a temp dir under the test fake adb).
"""

from __future__ import annotations

import gzip
import json
import os
import re
import shutil
import tarfile
import tempfile
import time
from pathlib import Path

from .adb import APP_DIR, AdbError
from .catalog import APPS
from .parsers import SAVE_EXTS

REMOTE_LIST = "/data/local/tmp/thor-backup-list.txt"
REMOTE_SCRIPT = "/data/local/tmp/thor-backup.sh"
REMOTE_TAR = "/data/local/tmp/thor-restore.tar"
STAGING = "/data/local/tmp/thor-restore"
CONFIG = APP_DIR / "config.json"
DEFAULT_DIR = Path.home() / "ThorBackups"

_D = lambda pkg, *sub: [f"sdcard/Android/data/{pkg}/files/{s}" for s in sub]

# Where each emulator keeps saves. "verified" = path seen on a real Thor; the others come
# from each emulator's documented layout and are simply skipped when they don't exist.
LOCATIONS = [
    {"id": "retroarch", "label": "RetroArch saves & states", "verified": True,
     "packages": ["com.retroarch", "com.retroarch.aarch64"],
     "paths": ["sdcard/RetroArch/saves", "sdcard/RetroArch/states"]
              + _D("com.retroarch", "saves", "states") + _D("com.retroarch.aarch64", "saves", "states")},
    {"id": "dolphin", "label": "Dolphin: GameCube memory cards, Wii saves, states", "verified": True,
     "packages": ["org.dolphinemu.dolphinemu"],
     "paths": _D("org.dolphinemu.dolphinemu", "GC", "Wii", "StateSaves")
              + ["sdcard/dolphin-emu/GC", "sdcard/dolphin-emu/Wii", "sdcard/dolphin-emu/StateSaves"]},
    {"id": "armsx2", "label": "ARMSX2 memory cards & states", "verified": True,
     "packages": ["com.armsx2"], "paths": _D("com.armsx2", "memcards", "sstates")},
    {"id": "nethersx2", "label": "NetherSX2 memory cards & states", "verified": False,
     "packages": ["xyz.aethersx2.android", "xyz.aethersx2.tturnip"],
     "paths": _D("xyz.aethersx2.android", "memcards", "sstates") + _D("xyz.aethersx2.tturnip", "memcards", "sstates")},
    {"id": "melonds", "label": "WatermelonDS / melonDS saves", "verified": True,
     "packages": ["me.magnum.melondualds", "me.magnum.melonds", "me.magnum.melonds.nightly"],
     "paths": _D("me.magnum.melondualds", "saves") + _D("me.magnum.melonds", "saves") + _D("me.magnum.melonds.nightly", "saves")},
    {"id": "duckstation", "label": "DuckStation memory cards & states", "verified": False,
     "packages": ["com.github.stenzek.duckstation"],
     "paths": _D("com.github.stenzek.duckstation", "memcards", "savestates")},
    {"id": "ppsspp", "label": "PPSSPP saves & states", "verified": False,
     "packages": ["org.ppsspp.ppsspp", "org.ppsspp.ppssppgold"],
     "paths": ["sdcard/PSP/SAVEDATA", "sdcard/PSP/PPSSPP_STATE"]
              + _D("org.ppsspp.ppsspp", "PSP/SAVEDATA", "PSP/PPSSPP_STATE")
              + _D("org.ppsspp.ppssppgold", "PSP/SAVEDATA", "PSP/PPSSPP_STATE")},
    {"id": "azahar", "label": "Azahar saves & states", "verified": False,
     "packages": ["org.azahar_emu.azahar"], "paths": _D("org.azahar_emu.azahar", "sdmc", "states")},
    {"id": "eden", "label": "Eden (Switch) saves", "verified": False,
     "packages": ["dev.eden.eden_emulator"], "paths": _D("dev.eden.eden_emulator", "nand/user/save")},
    {"id": "flycast", "label": "Flycast VMU saves", "verified": False,
     "packages": ["com.flycast.emulator"], "paths": _D("com.flycast.emulator", "data")},
]
ROM_SAVES = {"id": "rom_saves", "label": "Saves kept next to your games (melonDS, DraStic, RetroArch…)", "verified": True,
             "packages": ["me.magnum.melondualds", "me.magnum.melonds", "me.magnum.melonds.nightly",
                          "com.retroarch", "com.retroarch.aarch64", "com.dsemu.drastic"]}

_SAFE_NAME = re.compile(r"^(sdcard|storage)/[^\0]+$")


# ----------------------------------------------------------------------------- helpers
def q(s: str) -> str:
    """Single-quote for the device shell (mksh)."""
    return "'" + s.replace("'", "'\\''") + "'"


def _device_path(p: str) -> str:
    """'/storage/emulated/0/RetroArch/saves' or '/sdcard/x' -> 'sdcard/…'; SD cards stay 'storage/XXXX-XXXX/…'."""
    p = re.sub(r"^/(storage/emulated/0|storage/self/primary|sdcard)(?=/|$)", "/sdcard", p.rstrip("/"))
    return p.lstrip("/")


def run_script(adb, serial: str, script: str, timeout: float = 60) -> str:
    """Push a script and run it with sh: path lists can be longer than adb's command-line limit."""
    fd, local = tempfile.mkstemp(suffix=".sh", prefix="thor-backup-")
    try:
        with os.fdopen(fd, "w", newline="\n") as f:
            f.write(script)
        adb.push(serial, local, REMOTE_SCRIPT)
        return adb.shell(serial, f"sh {REMOTE_SCRIPT}; rm -f {REMOTE_SCRIPT}", timeout=timeout)
    finally:
        os.unlink(local)


def safe_member(name: str) -> bool:
    return bool(_SAFE_NAME.match(name)) and ".." not in name.split("/") and not name.startswith("/")


def device_folder(snapshot: dict) -> str:
    ident = snapshot.get("identity") or {}
    raw = f'{ident.get("model") or "Android"}-{ident.get("serialno") or "device"}'
    return re.sub(r"[^A-Za-z0-9._-]+", "-", raw).strip("-")


# ----------------------------------------------------------------------------- config
def load_config() -> dict:
    try:
        return json.loads(CONFIG.read_text())
    except (OSError, ValueError):
        return {}


def backup_dir() -> Path:
    return Path(load_config().get("backup_dir") or DEFAULT_DIR)


def set_backup_dir(raw: str) -> Path:
    raw = (raw or "").strip()
    if not raw:
        raise AdbError("Choose a folder for the backups")
    path = Path(os.path.expanduser(raw))
    if not path.is_absolute():
        raise AdbError("Use a full path, e.g. ~/ThorBackups or a mounted NAS share")
    try:
        path.mkdir(parents=True, exist_ok=True)
        probe = path / ".thor-analyzer-write-test"
        probe.write_text("ok")
        probe.unlink()
    except OSError as e:
        raise AdbError(f"Can't write to {path}: {e.strerror or e}") from e
    cfg = load_config()
    cfg["backup_dir"] = str(path)
    CONFIG.parent.mkdir(parents=True, exist_ok=True)
    CONFIG.write_text(json.dumps(cfg, indent=2))
    return path


def dir_info() -> dict:
    path = backup_dir()
    info = {"dir": str(path), "default": str(DEFAULT_DIR), "exists": path.is_dir(), "free_bytes": None}
    if info["exists"]:
        try:
            info["free_bytes"] = shutil.disk_usage(path).free
        except OSError:
            pass
    return info


# ----------------------------------------------------------------------------- plan
def candidate_sources(snapshot: dict) -> list[dict]:
    """Every location worth checking on this console, before we know what exists."""
    sources = [dict(loc, paths=list(loc["paths"])) for loc in LOCATIONS]
    ra = next(s for s in sources if s["id"] == "retroarch")
    for cfg in (snapshot.get("emu_configs") or {}).values():   # custom RetroArch save/state folders
        values = (cfg.get("cfg") or {}).get("values") or {}
        for key in ("savefile_directory", "savestate_directory"):
            v = values.get(key)
            if v and v.startswith("/") and _device_path(v) not in ra["paths"]:
                ra["paths"].append(_device_path(v))
    lib = snapshot.get("library") or {}
    roots = lib.get("roots") or []
    rom_saves = []
    for f in lib.get("files") or []:
        name = f["rel"].rsplit("/", 1)[-1]
        ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
        if ext in SAVE_EXTS and not name.startswith("._") and f["root"] < len(roots):
            rom_saves.append(_device_path(f'{roots[f["root"]]["path"]}/{f["rel"]}'))
    sources.append(dict(ROM_SAVES, paths=rom_saves))
    return sources


def plan(adb, serial: str, snapshot: dict) -> dict:
    """Which save locations exist on the console, their size, and which emulators are running."""
    sources = candidate_sources(snapshot)
    paths = [p for s in sources for p in s["paths"]]
    pkgs = sorted({p for s in sources for p in s["packages"]})
    script = ('R=""\n'
              f"for p in {' '.join(q(p) for p in paths) or q('')}; do\n"
              '  [ -n "$p" ] && [ -e "$R/$p" ] && echo "D|$(du -sk "$R/$p" 2>/dev/null | cut -f1)|$p"\n'
              "done\n"
              f"for k in {' '.join(pkgs)}; do pidof $k >/dev/null 2>&1 && echo \"RUN|$k\"; done\n"
              "echo END\n")
    out = run_script(adb, serial, script, timeout=120)
    found, running = {}, []
    for line in out.splitlines():
        parts = line.split("|", 2)
        if parts[0] == "D" and len(parts) == 3:
            found[parts[2]] = int(parts[1]) * 1024 if parts[1].isdigit() else 0
        elif parts[0] == "RUN" and len(parts) == 2:
            running.append(parts[1])
    result = []
    for s in sources:
        present = [{"path": p, "bytes": found[p]} for p in s["paths"] if p in found]
        if present:
            result.append({"id": s["id"], "label": s["label"], "verified": s["verified"], "packages": s["packages"],
                           "paths": present, "bytes": sum(x["bytes"] for x in present)})
    return {"sources": result, "bytes": sum(s["bytes"] for s in result), "running": running}


# ----------------------------------------------------------------------------- backup
def run(adb, serial: str, snapshot: dict, dest_root: Path | None = None, label: str = "") -> dict:
    dest_root = Path(dest_root or backup_dir())
    p = plan(adb, serial, snapshot)
    paths = [x["path"] for s in p["sources"] for x in s["paths"]]
    if not paths:
        raise AdbError("No save folders found on the console yet. Play a game once so the emulator creates them.")
    folder = dest_root / device_folder(snapshot)
    try:
        folder.mkdir(parents=True, exist_ok=True)
    except OSError as e:
        raise AdbError(f"Can't create {folder}: {e.strerror or e}") from e
    name = time.strftime("%Y-%m-%d_%H%M%S") + (f"_{label}" if label else "")
    with tempfile.TemporaryDirectory(prefix="thor-backup-") as tmp:
        lst = Path(tmp) / "list.txt"
        lst.write_text("\n".join(paths) + "\n")
        adb.push(serial, str(lst), REMOTE_LIST)
        raw = Path(tmp) / "backup.tar"
        adb.exec_out_to_file(serial, f'R=""; tar -cf - -C "$R/" -T {REMOTE_LIST} 2>/dev/null; rm -f {REMOTE_LIST}', str(raw))
        try:
            with tarfile.open(raw) as tf:
                members = [m for m in tf.getmembers() if m.isfile()]
        except tarfile.TarError as e:
            raise AdbError(f"The console sent an unreadable archive ({e}). Nothing was saved.") from e
        if not members:
            raise AdbError("The console sent an empty archive. Nothing was saved.")
        target = folder / f"{name}.tar.gz"
        with open(raw, "rb") as src, gzip.open(target, "wb", compresslevel=6) as dst:
            shutil.copyfileobj(src, dst)
    ident = snapshot.get("identity") or {}
    manifest = {
        "format": 1, "created": time.strftime("%Y-%m-%dT%H:%M:%S"), "label": label,
        "device": {"model": ident.get("model"), "serialno": ident.get("serialno"), "firmware": ident.get("firmware_version")},
        "sources": p["sources"], "files": len(members), "bytes": sum(m.size for m in members),
        "archive": target.name, "archive_bytes": target.stat().st_size,
        "apps": {a["package"]: a.get("version_name") for a in snapshot.get("apps") or []
                 if any(a["package"] in s["packages"] for s in p["sources"])},
        "running_during_backup": p["running"],
    }
    (folder / f"{name}.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False))
    return {**manifest, "file": str(target.relative_to(dest_root))}


def list_backups(dest_root: Path | None = None) -> list[dict]:
    dest_root = Path(dest_root or backup_dir())
    out = []
    for mf in dest_root.glob("*/*.json"):
        try:
            m = json.loads(mf.read_text())
        except (OSError, ValueError):
            continue
        archive = mf.with_name(m.get("archive") or mf.stem + ".tar.gz")
        if archive.is_file():
            out.append({**m, "file": str(archive.relative_to(dest_root)), "folder": mf.parent.name})
    out.sort(key=lambda m: m.get("created") or "", reverse=True)
    return out


# ----------------------------------------------------------------------------- restore
def _open_backup(dest_root: Path, rel: str) -> tuple[Path, dict]:
    path = (dest_root / (rel or "")).resolve()
    if dest_root.resolve() not in path.parents or not path.name.endswith(".tar.gz") or not path.is_file():
        raise AdbError("Backup not found")
    mf = path.with_name(path.name[:-len(".tar.gz")] + ".json")
    try:
        return path, json.loads(mf.read_text())
    except (OSError, ValueError) as e:
        raise AdbError("This backup has no readable manifest") from e


def restore(adb, serial: str, snapshot: dict, rel: str, source_ids: list[str], dest_root: Path | None = None) -> dict:
    dest_root = Path(dest_root or backup_dir())
    path, manifest = _open_backup(dest_root, rel)
    chosen = [s for s in manifest["sources"] if s["id"] in set(source_ids or [])]
    if not chosen:
        raise AdbError("Pick at least one thing to restore")
    serialno = (snapshot.get("identity") or {}).get("serialno")
    if manifest["device"].get("serialno") and serialno and manifest["device"]["serialno"] != serialno:
        raise AdbError("This backup comes from another console. Restoring it here is not supported.")

    now = plan(adb, serial, snapshot)
    involved = {p for s in chosen for p in s["packages"]}
    running = [p for p in now["running"] if p in involved]
    if running:
        names = ", ".join(APPS.get(p, {}).get("name", p) for p in running)
        raise AdbError(f"Close {names} first (swipe it away in Recents), then restore again.")

    installed = {a["package"] for a in snapshot.get("apps") or []}
    prefixes = [x["path"].rstrip("/") for s in chosen for x in s["paths"]]
    skipped = set()
    with tempfile.TemporaryDirectory(prefix="thor-restore-") as tmp:
        sel = Path(tmp) / "restore.tar"
        count = 0
        with tarfile.open(path, "r:gz") as src, tarfile.open(sel, "w") as dst:
            for m in src:
                if not m.isfile() or not safe_member(m.name):
                    continue
                if not any(m.name == p or m.name.startswith(p + "/") for p in prefixes):
                    continue
                parts = m.name.split("/")
                if parts[:3] == ["sdcard", "Android", "data"] and len(parts) > 3 and parts[3] not in installed:
                    skipped.add(parts[3])   # never create data folders for apps that aren't installed
                    continue
                dst.addfile(m, src.extractfile(m))
                count += 1
        if not count:
            raise AdbError("Nothing to restore for the selected items"
                           + (f" ({', '.join(sorted(skipped))} not installed)" if skipped else ""))
        safety = run(adb, serial, snapshot, dest_root, label="before-restore")
        adb.push(serial, str(sel), REMOTE_TAR, timeout=300)
    script = (f'R=""; S={STAGING}\n'
              f'rm -rf "$S"; mkdir -p "$S" && tar -xf {REMOTE_TAR} -C "$S" || {{ echo "FAIL|extract"; exit 0; }}\n'
              'cd "$S" && find . -type f | while IFS= read -r f; do\n'
              '  t="$R/${f#./}"; mkdir -p "$(dirname "$t")" 2>/dev/null\n'
              '  if cat "$f" > "$t"; then touch -r "$f" "$t" 2>/dev/null; echo "OK|${f#./}"; else echo "FAIL|${f#./}"; fi\n'
              'done\n'
              f'cd /; rm -rf "$S" {REMOTE_TAR}; echo END\n')
    out = run_script(adb, serial, script, timeout=600)
    ok = [l[3:] for l in out.splitlines() if l.startswith("OK|")]
    failed = [l[5:] for l in out.splitlines() if l.startswith("FAIL|")]
    return {"restored": len(ok), "failed": failed, "skipped_not_installed": sorted(skipped),
            "safety_backup": safety["file"], "sources": [s["label"] for s in chosen]}
