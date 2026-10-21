"""Install updates from the app (backlog B-25).

The PC downloads the right APK from the project's own release, checks it, and installs it
with `adb install -r`, which updates the app in place: saves, settings and BIOS paths are kept.
It never uninstalls anything (that would wipe the app's data) and never downgrades.

Checks before installing:
- the download comes from a known host and matches the published size / SHA-256 digest;
- the package name inside the APK's manifest equals the installed app's;
- its versionCode is higher than the installed one.
Android itself refuses an APK signed by someone else (INSTALL_FAILED_UPDATE_INCOMPATIBLE).
"""

from __future__ import annotations

import hashlib
import re
import struct
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

from .adb import APP_DIR, AdbError
from .updates import compare

CACHE_DIR = APP_DIR / "apk-cache"
ALLOWED_HOSTS = {
    "github.com", "objects.githubusercontent.com", "release-assets.githubusercontent.com",
    "stable.eden-emu.dev", "git.eden-emu.dev", "dl.dolphin-emu.org", "buildbot.libretro.com",
}
# Builds for other CPUs, other devices, or benchmark-spoofing variants that may use another package id.
SKIP = re.compile(r"(x86|armeabi|arm32|armv7|chromeos|antutu|pubg|ludashi|redmagic|legacy-xr|[-_]xr\b|\broot-|elite|_ra32|ios)", re.I)
PREFER = ["arm64-v8a", "arm64", "android64", "universal", "nonroot", "mainline", "standard", "vanilla"]

INSTALL_ERRORS = {
    "INSTALL_FAILED_UPDATE_INCOMPATIBLE": "The installed app was signed by someone else (another fork or the Play Store build). "
                                          "Updating would require uninstalling it, which wipes its data, so Thor Analyzer won't do that. "
                                          "Back up its saves, then reinstall it by hand if you really want this build.",
    "INSTALL_FAILED_VERSION_DOWNGRADE": "This file is older than the installed version.",
    "INSTALL_FAILED_INSUFFICIENT_STORAGE": "Not enough free space on the Thor.",
    "INSTALL_FAILED_USER_RESTRICTED": "The install was declined on the Thor (Play Protect or 'Install via USB'). Accept the prompt and retry.",
    "INSTALL_FAILED_VERIFICATION_FAILURE": "Play Protect blocked the install. Accept the prompt on the Thor and retry.",
    "INSTALL_FAILED_OLDER_SDK": "This build needs a newer Android version than the Thor's.",
    "INSTALL_PARSE_FAILED": "The APK is damaged or incomplete. It will be downloaded again next time.",
}


class InstallError(AdbError):
    pass


# ----------------------------------------------------------------------------- APK manifest
_ATTR_IDS = {0x0101021B: "versionCode", 0x0101021C: "versionName", 0x0101020C: "minSdkVersion"}


def _strings(buf: bytes, off: int) -> list[str]:
    _, header, _, count, _, flags, start, _ = struct.unpack_from("<HHIIIIII", buf, off)
    utf8 = bool(flags & 0x100)
    out = []
    for i in range(count):
        p = off + start + struct.unpack_from("<I", buf, off + header + 4 * i)[0]
        if utf8:
            p += 2 if buf[p] & 0x80 else 1            # utf-16 length, unused
            n = buf[p]
            if n & 0x80:
                n, p = ((n & 0x7F) << 8) | buf[p + 1], p + 2
            else:
                p += 1
            out.append(buf[p:p + n].decode("utf-8", "replace"))
        else:
            n = struct.unpack_from("<H", buf, p)[0]
            p += 2
            if n & 0x8000:
                n = ((n & 0x7FFF) << 16) | struct.unpack_from("<H", buf, p)[0]
                p += 2
            out.append(buf[p:p + 2 * n].decode("utf-16-le", "replace"))
    return out


def parse_axml(buf: bytes) -> dict:
    """Read package / versionCode / versionName / minSdk from a binary AndroidManifest.xml."""
    if struct.unpack_from("<H", buf, 0)[0] != 0x0003:
        raise InstallError("Not an Android manifest")
    off, strings, res_ids, info = struct.unpack_from("<H", buf, 2)[0], [], [], {}
    while off + 8 <= len(buf):
        ctype, header, size = struct.unpack_from("<HHI", buf, off)
        if size < 8:
            break
        if ctype == 0x0001:
            strings = _strings(buf, off)
        elif ctype == 0x0180:
            res_ids = list(struct.unpack_from(f"<{(size - header) // 4}I", buf, off + header))
        elif ctype == 0x0102:
            ext = off + header
            name = strings[struct.unpack_from("<I", buf, ext + 4)[0]]
            astart, asize, count = struct.unpack_from("<HHH", buf, ext + 8)
            if name in ("manifest", "uses-sdk"):
                for i in range(count):
                    a = ext + astart + i * asize
                    _, nidx, raw, _, _, dtype, data = struct.unpack_from("<IIIHBBI", buf, a)
                    key = _ATTR_IDS.get(res_ids[nidx]) if nidx < len(res_ids) and res_ids[nidx] in _ATTR_IDS \
                        else (strings[nidx] if nidx < len(strings) else "")
                    if dtype == 0x03 or raw != 0xFFFFFFFF:      # string
                        value = strings[raw if raw != 0xFFFFFFFF else data]
                    else:                                         # int (dec/hex)
                        value = data
                    if key in ("package", "versionCode", "versionName", "minSdkVersion"):
                        info.setdefault(key, value)
            if name == "application":
                break
        off += size
    if "package" not in info:
        raise InstallError("Couldn't read the package name from this APK")
    vc = info.get("versionCode")
    return {"package": info["package"], "version_code": int(vc) if str(vc).isdigit() else None,
            "version_name": info.get("versionName"), "min_sdk": info.get("minSdkVersion")}


def apk_manifest(path: Path) -> dict:
    try:
        with zipfile.ZipFile(path) as z:
            return parse_axml(z.read("AndroidManifest.xml"))
    except (zipfile.BadZipFile, KeyError, struct.error, IndexError) as e:
        raise InstallError(f"Not a valid APK ({e.__class__.__name__})") from e


# ----------------------------------------------------------------------------- choosing the file
def release_assets(source: dict, release: dict, package: str) -> list[dict]:
    """APK files of a release. Dolphin and RetroArch publish theirs outside GitHub: built from a URL template."""
    if source.get("apk_url"):
        tag = release.get("tag") or ""
        url = source["apk_url"].format(tag=tag, version=tag.lstrip("vV"))
        return [{"name": url.rsplit("/", 1)[-1], "url": url, "size": None, "digest": None}]
    return [a for a in release.get("assets") or [] if a.get("name", "").lower().endswith(".apk")]


def choose_asset(package: str, source: dict, release: dict, app: dict, sdk: int) -> dict:
    flavors = source.get("flavors")
    want = None
    if flavors:   # keep the flavour that's installed (Azahar vanilla/googleplay, Eden standard/optimized…)
        installed = (app.get("version_name") or "").lower()
        want = next((f for f in flavors if f in installed), flavors[0])
    best = None
    for a in release_assets(source, release, package):
        n = a["name"].lower()
        if ("fdroid" in n) != package.endswith(".fdroid") or (want and want not in n) or SKIP.search(n):
            continue
        m = re.search(r"sdk(\d+)", n)
        if m and sdk and int(m.group(1)) > sdk:
            continue
        score = (int(m.group(1)) if m else 0) + sum(10 for p in PREFER if p in n) - (50 if "legacy" in n else 0)
        key = (score, -len(n))
        if best is None or key > best[0]:
            best = (key, a)
    if not best:
        raise InstallError("No APK in this release fits the Thor. Update it from the project's page instead.")
    return best[1]


# ----------------------------------------------------------------------------- download
def _host_ok(url: str) -> bool:
    u = urllib.parse.urlparse(url)
    return u.scheme == "https" and (u.hostname or "") in ALLOWED_HOSTS


def download(asset: dict, dest: Path, progress=None, opener=urllib.request.urlopen) -> Path:
    url = asset["url"]
    if not _host_ok(url):
        raise InstallError(f"Refusing to download from {urllib.parse.urlparse(url).hostname}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_suffix(dest.suffix + ".part")
    sha = hashlib.sha256()
    try:
        with opener(urllib.request.Request(url, headers={"User-Agent": "thor-analyzer"}), timeout=60) as r:
            if not _host_ok(r.geturl()):
                raise InstallError("The download was redirected to an unexpected host")
            total = int(r.headers.get("Content-Length") or asset.get("size") or 0)
            done = 0
            with open(part, "wb") as f:
                while chunk := r.read(1 << 20):
                    f.write(chunk)
                    sha.update(chunk)
                    done += len(chunk)
                    if progress:
                        progress(done, total)
    except OSError as e:
        part.unlink(missing_ok=True)
        raise InstallError(f"Download failed: {e}") from e
    if asset.get("size") and done != asset["size"]:
        part.unlink(missing_ok=True)
        raise InstallError("The download is incomplete. Try again.")
    digest = asset.get("digest") or ""
    if digest.startswith("sha256:") and digest[7:].lower() != sha.hexdigest():
        part.unlink(missing_ok=True)
        raise InstallError("The download doesn't match the published checksum. Nothing was installed.")
    part.replace(dest)
    return dest


# ----------------------------------------------------------------------------- install
def check_apk(path: Path, app: dict) -> dict:
    m = apk_manifest(path)
    if m["package"] != app["package"]:
        raise InstallError(f"This APK is {m['package']}, not {app['package']}. Nothing was installed.")
    have, new = app.get("version_code"), m["version_code"]
    if have is not None and new is not None:
        if new == have:
            raise InstallError(f"Version {m['version_name']} is already installed.")
        if new < have:
            if compare(app.get("version_name"), m["version_name"]) == "update":
                # Seen with ARMSX2: 2.6.1 had versionCode 88790155, 2.8.3 has 1754.
                raise InstallError(
                    f"{m['version_name']} is newer by name, but the project changed its internal numbering "
                    f"(build code {new} < installed {have}), so Android treats it as a downgrade and can't update in place. "
                    "The only way is to uninstall and reinstall, which wipes the app's data: back up its saves first "
                    "(Backups page), or keep the current version.")
            raise InstallError(f"This APK ({m['version_name']}) is older than the installed version. Downgrades aren't allowed.")
    return m


def parse_install_output(out: str) -> None:
    if "Success" in out:
        return
    code = re.search(r"(INSTALL_[A-Z_]+)", out or "")
    if code:
        key = next((k for k in INSTALL_ERRORS if code.group(1).startswith(k)), None)
        raise InstallError(INSTALL_ERRORS.get(key, "") or f"Android refused the install ({code.group(1)}).")
    raise InstallError((out or "adb install failed").strip()[-300:])


def package_state(adb, serial: str, package: str) -> dict:
    out = adb.shell(serial, f"dumpsys package {package} | grep -m3 -E 'versionName=|versionCode=|firstInstallTime='")
    info = {}
    for key, rx in (("version_name", r"versionName=(\S+)"), ("version_code", r"versionCode=(\d+)"),
                    ("first_install", r"firstInstallTime=([\d\- :]+)")):
        m = re.search(rx, out)
        info[key] = m.group(1).strip() if m else None
    return info


def install(adb, serial: str, app: dict, apk: Path, timeout: float = 900) -> dict:
    """adb install -r, then confirm the new version and that the app's data was kept (same first-install date)."""
    if not re.fullmatch(r"[A-Za-z0-9_.]+", app["package"]):
        raise InstallError("Invalid package name")
    before = package_state(adb, serial, app["package"])
    res = adb.run(["install", "-r", str(apk)], timeout=timeout, serial=serial)
    parse_install_output((res.stdout or "") + (res.stderr or ""))
    after = package_state(adb, serial, app["package"])
    return {"before": before, "after": after,
            "data_kept": bool(before["first_install"]) and before["first_install"] == after["first_install"]}
