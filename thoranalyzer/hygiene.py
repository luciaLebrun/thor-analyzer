"""ROM hygiene (backlog B-11): problems in the game folders that frontends and emulators trip over.

Works on the flat file list the collector gathers from ROMs/ (relative path + size), so it
needs no extra round-trip to the console. Accepted extensions per folder come from ES-DE's
Android system list (esde_systems.py), since that's what Cocoon and ES-DE filter on.
"""

from __future__ import annotations

import difflib
import posixpath
import re
from collections import defaultdict

from .catalog import FOLDER_SYSTEM
from .esde_systems import EXTENSIONS
from .parsers import AUX_EXTS, SAVE_EXTS, is_junk
from .rules_base import finding

CD_SYSTEMS = {"psx", "segacd", "saturn", "pcenginecd", "dreamcast", "3do", "neogeocd", "pcfx", "amigacd32", "cdimono1"}
MULTIDISC_SYSTEMS = CD_SYSTEMS | {"ps2", "gc", "wii"}
DISC_TAG = re.compile(r"\s*\((?:disc|disk|cd)\s*(\d+)[^)]*\)", re.I)
TRACK_TAG = re.compile(r"\s*\(track\s*\d+\)$", re.I)
SCENE_NUMBER = re.compile(r"^\d{1,5}\s*-\s*")   # "4689 - Mario Party DS" style release numbering
BIOS_NAME = re.compile(r"(?i)\bscph[-_ ]?\d{4,5}")


def _mb(n: int) -> str:
    return f"{n / 1048576:.0f} MB" if n >= 1048576 else f"{max(n, 0) / 1024:.0f} KB"


def _files(s: dict) -> list[dict]:
    """Annotate each library file with the bits every check needs."""
    lib = s.get("library") or {}
    roots = lib.get("roots") or []
    out = []
    for f in lib.get("files") or []:
        parts = f["rel"].split("/")
        name = parts[-1]
        stem, ext = posixpath.splitext(name)
        out.append({
            **f,
            "parts": parts,
            "name": name,
            "stem": stem,
            "ext": ext.lower().lstrip("."),
            "dir": posixpath.dirname(f["rel"]),
            "system": parts[0] if len(parts) > 1 else None,
            "junk": is_junk(parts),
            "nested_bios": len(parts) > 2 and parts[0].lower() != "bios" and any(p.lower() == "bios" for p in parts[1:-1]),
            "root_path": roots[f["root"]]["path"] if f["root"] < len(roots) else "",
        })
    return out


def _is_game(f: dict) -> bool:
    return (f["system"] is not None and f["system"].lower() != "bios" and not f["junk"]
            and not f["nested_bios"] and f["ext"] not in AUX_EXTS)


def check(s: dict) -> list[dict]:
    files = _files(s)
    if not files:
        return []
    out: list[dict] = []
    F = lambda id, *a, **k: out.append(finding(f"hyg_{id}", "library", *a, **k))

    # 1. Junk from macOS / Windows copies
    junk = [f for f in files if f["junk"]]
    if junk:
        groups: dict[str, list] = defaultdict(list)
        for f in junk:
            p = f["parts"]
            key = "/".join(p[:p.index("__MACOSX") + 1]) + "/" if "__MACOSX" in p else f["rel"]
            groups[key].append(f)
        F("junk", "No macOS/Windows junk files", "info",
          current=f"{len(junk)} junk file{'s' if len(junk) > 1 else ''} ({_mb(sum(f['size'] for f in junk))})", recommended="Delete them",
          why=("__MACOSX folders, ._ files and .DS_Store are left behind when an archive is made on a Mac. They aren't games, "
               "but some frontends list the ._ copies as broken entries."),
          how=["Delete them with a file manager (Solid Explorer, MiXplorer)"],
          details=[f"{k} ({len(v)} file{'s' if len(v) > 1 else ''})" if k.endswith("/") else k for k, v in sorted(groups.items())])

    # 2. BIOS files outside roms/bios
    bios = [f for f in files if not f["junk"] and f["system"] and f["system"].lower() != "bios"
            and (f["nested_bios"] or BIOS_NAME.search(f["name"]))]
    if bios:
        dirs: dict[str, list] = defaultdict(list)
        for f in bios:   # group by the top BIOS folder (roms/ps2/Bios/), not every sub-folder
            p = f["parts"]
            top = next((i for i, x in enumerate(p[1:-1], 1) if x.lower() == "bios"), None)
            dirs["/".join(p[:top + 1]) if top else f["dir"]].append(f)
        zipped = [f for f in bios if f["ext"] in ("zip", "7z", "rar")]
        F("bios_location", "BIOS files are in roms/bios", "warn", "low",
          current=f"{len(bios)} BIOS file{'s' if len(bios) > 1 else ''} in {len(dirs)} other folder{'s' if len(dirs) > 1 else ''}",
          recommended="One unzipped copy in roms/bios",
          why=("RetroArch, Cocoon and most setup guides look for BIOS files in roms/bios. Copies spread across system folders "
               "are easy to lose track of, and standalone emulators (ARMSX2, DuckStation) import their own copy anyway."
               + (" Emulators don't read BIOS files from inside a .zip, so unzip them." if zipped else "")),
          how=["Move the BIOS files to roms/bios (unzipped)", "Then point RetroArch's System/BIOS directory at roms/bios"],
          source="junub",
          details=[f"{d}/ ({len(v)} file{'s' if len(v) > 1 else ''})" for d, v in sorted(dirs.items())]
          + [f"{f['rel']} (archive)" for f in zipped])

    by_dir: dict[tuple, list] = defaultdict(list)
    for f in files:
        if f["system"] and not f["junk"]:
            by_dir[(f["root"], f["dir"])].append(f)

    # 3. Saves whose game was renamed or removed
    orphans, renamed = [], 0
    for (_, d), group in sorted(by_dir.items()):
        games = {g["stem"].lower(): g["stem"] for g in group if _is_game(g)}
        saves = {(g["stem"].lower(), g["ext"]) for g in group if g["ext"] in SAVE_EXTS}
        for f in group:
            if f["ext"] not in SAVE_EXTS or f["stem"].lower() in games:
                continue
            match = difflib.get_close_matches(f["stem"], list(games.values()), n=1, cutoff=0.6)
            if not match:
                orphans.append(f"{f['rel']} → no matching game")
            elif (match[0].lower(), f["ext"]) in saves:
                orphans.append(f"{f['rel']} → “{match[0]}” already has its own .{f['ext']}; this is probably an older copy")
            else:
                renamed += 1
                orphans.append(f"{f['rel']} → probably “{match[0]}”, which has no .{f['ext']} yet")
    if orphans:
        F("orphan_saves", "Saves match their game's file name", "warn" if renamed else "info",
          "medium" if renamed else "low",
          current=f"{len(orphans)} save file{'s' if len(orphans) > 1 else ''} without a matching game",
          recommended="Save named exactly like its game",
          why=("Emulators that keep saves next to the game (melonDS, RetroArch) look for a save with the game's exact file "
               "name. When a game is renamed, its progress silently stops loading. "
               + ("Some of these look like progress that isn't being loaded right now. " if renamed else
                  "Here the games already have their own saves, so these look like older leftovers. ")
               + "Compare dates or try both before deleting anything."),
          how=["Back up first (Backups page)",
               "Renamed game without a save: rename the old save to match the game exactly, keeping its extension",
               "Game that already has a save: keep the newer one; delete or archive the other"],
          details=orphans)

    # 4. Formats the frontend won't show
    unsupported: dict[str, list] = defaultdict(list)
    unknown_folders = set()
    for f in files:
        if not _is_game(f) or len(f["parts"]) < 2:
            continue
        sysname = f["system"].lower()
        accepted = EXTENSIONS.get(sysname)
        if accepted is None:
            if sysname not in FOLDER_SYSTEM:
                unknown_folders.add(f["system"])
            continue
        if f["ext"] not in accepted:
            unsupported[f["system"]].append(f)
    if unsupported:
        F("formats", "Every game is in a format its folder accepts", "warn", "low",
          current=", ".join(f"{k}: {len(v)} file{'s' if len(v) > 1 else ''}" for k, v in sorted(unsupported.items())),
          recommended="Formats listed by ES-DE for that system",
          why=("Frontends only show files with the extensions a system accepts, so these games are invisible in Cocoon or "
               "ES-DE, and the emulator may not open them either (e.g. PS2 emulators can't read .zip)."),
          how=["Extract or convert them (PS1/PS2/Dreamcast → .chd, GameCube/Wii → .rvz)", "Or move them to the right system folder"],
          source="esde_systems",
          details=[f"{f['rel']} (.{f['ext']})" for v in unsupported.values() for f in v])
    if unknown_folders:
        F("folders", "System folders use ES-DE names", "info",
          current=", ".join(sorted(unknown_folders)), recommended="ES-DE folder names (ps2, n3ds, gc…)",
          why="Frontends map folders to systems by name. A folder they don't recognise is skipped entirely.",
          how=["Rename the folder to its ES-DE name (see the ES-DE folder template)"], source="esde_dirs",
          details=sorted(unknown_folders))

    # 5. .bin tracks without a .cue
    lonely = []
    for (_, d), group in by_dir.items():
        if group[0]["system"].lower() not in CD_SYSTEMS:
            continue
        sheets = {g["stem"].lower() for g in group if g["ext"] in ("cue", "gdi", "ccd", "m3u")}
        has_gdi = any(g["ext"] == "gdi" for g in group)
        for f in group:
            if f["ext"] == "bin" and not has_gdi and TRACK_TAG.sub("", f["stem"]).lower() not in sheets:
                lonely.append(f["rel"])
    if lonely:
        F("bin_cue", "Disc images have their .cue sheet", "warn", "low",
          current=f"{len(lonely)} .bin without a .cue", recommended=".cue next to every .bin (or convert to .chd)",
          why="A .bin disc image doesn't describe its tracks; without the .cue most emulators won't boot it or lose the music.",
          how=["Copy the matching .cue from the original dump", "Better: convert BIN/CUE to a single .chd (chdman or CHDroid)"],
          source="pack", details=sorted(lonely))

    # 6. Multi-disc games without a playlist
    multi = []
    for (_, d), group in by_dir.items():
        if group[0]["system"].lower() not in MULTIDISC_SYSTEMS:
            continue
        playlists = {g["stem"].lower() for g in group if g["ext"] == "m3u"}
        has_cue = any(g["ext"] == "cue" for g in group)
        discs: dict[str, set] = defaultdict(set)
        for g in group:
            # A BIN/CUE disc is counted once, by its .cue; other formats (.chd, .iso, .rvz…) by the file itself.
            counted = g["ext"] == "cue" or (_is_game(g) and not (g["ext"] == "bin" and has_cue))
            m = DISC_TAG.search(g["stem"])
            if counted and m:
                discs[DISC_TAG.sub("", g["stem"]).strip()].add(m.group(1))
        for title, nums in sorted(discs.items()):
            if len(nums) > 1 and title.lower() not in playlists:
                multi.append(f"{d}/{title} ({len(nums)} discs)")
    if multi:
        F("m3u", "Multi-disc games have an .m3u playlist", "info",
          current=f"{len(multi)} multi-disc game{'s' if len(multi) > 1 else ''} without .m3u", recommended="Game.m3u listing each disc",
          why="With an .m3u the frontend shows one entry per game and the emulator can swap discs from its menu.",
          how=["Create “Title.m3u” next to the discs, with one disc file name per line", "Point the frontend at the .m3u"],
          source="esde_guide", details=multi)

    # 7. The same game twice
    titles: dict[tuple, list] = defaultdict(list)
    for f in files:
        if _is_game(f):
            titles[(f["system"].lower(), SCENE_NUMBER.sub("", f["stem"]).lower())].append(f)
    dups = {k: v for k, v in titles.items() if len(v) > 1}
    if dups:
        wasted = sum(sum(x["size"] for x in v) - max(x["size"] for x in v) for v in dups.values())
        F("duplicates", "No duplicate games", "info",
          current=f"{len(dups)} game{'s' if len(dups) > 1 else ''} stored twice (up to {_mb(wasted)} to reclaim)",
          recommended="One copy per game",
          why="Duplicates show up twice in the frontend and split your saves between two file names.",
          how=["Keep the compressed or newest copy, move its save if needed, delete the other"],
          details=[" + ".join(f"{x['root_path']}/{x['rel']} ({_mb(x['size'])})" for x in v) for v in dups.values()])

    # 8. Files lying at the top of ROMs/
    loose = [f for f in files if f["system"] is None and not f["junk"]]
    if loose:
        F("loose", "No loose files at the top of the ROMs folder", "info",
          current=f"{len(loose)} file{'s' if len(loose) > 1 else ''}", recommended="Inside a system folder",
          why="Frontends only look inside system folders, so these files are never listed.",
          how=["Move each file into its system folder (e.g. roms/gba)"], source="esde_dirs",
          details=[f"{f['root_path']}/{f['rel']}" for f in loose])
    return out
