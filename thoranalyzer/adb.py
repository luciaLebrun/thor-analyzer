"""Thin wrapper around the `adb` binary.

Everything that talks to the console goes through this module. We shell out
to Google's official adb instead of re-implementing the protocol: it handles
USB, Wi-Fi pairing (Android 11+), mDNS discovery and RSA auth for us.
"""

from __future__ import annotations

import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path

APP_DIR = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")) / "thor-analyzer"

PLATFORM_TOOLS_URLS = {
    "linux": "https://dl.google.com/android/repository/platform-tools-latest-linux.zip",
    "darwin": "https://dl.google.com/android/repository/platform-tools-latest-darwin.zip",
    "win32": "https://dl.google.com/android/repository/platform-tools-latest-windows.zip",
}

# Inputs we forward to adb are validated first. We never go through a local
# shell (subprocess gets an argv list), but strict validation keeps error
# messages friendly and rejects anything that is obviously not a device.
SERIAL_RE = re.compile(r"^[A-Za-z0-9._:\-]{1,128}$")
HOST_RE = re.compile(r"^[A-Za-z0-9.\-]{1,253}$|^\[?[0-9A-Fa-f:]{2,45}\]?$")
PAIR_CODE_RE = re.compile(r"^\d{6}$")


class AdbError(Exception):
    """Raised when adb is missing or a command fails in a way the UI should show."""


def _exe(name: str) -> str:
    return name + ".exe" if sys.platform == "win32" else name


def find_adb() -> str | None:
    """Locate adb: env override, our managed copy, PATH, then the Android SDK."""
    candidates = [
        os.environ.get("THOR_ANALYZER_ADB"),
        str(APP_DIR / "platform-tools" / _exe("adb")),
        shutil.which("adb"),
        str(Path.home() / "Android" / "Sdk" / "platform-tools" / _exe("adb")),
    ]
    for c in candidates:
        if c and os.path.isfile(c) and os.access(c, os.X_OK):
            return c
    return None


def install_platform_tools(url: str | None = None) -> str:
    """Download Google's platform-tools into APP_DIR and return the adb path."""
    url = url or PLATFORM_TOOLS_URLS.get(sys.platform, PLATFORM_TOOLS_URLS["linux"])
    APP_DIR.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        zpath = Path(tmp) / "platform-tools.zip"
        try:
            with urllib.request.urlopen(url, timeout=120) as resp, open(zpath, "wb") as out:
                shutil.copyfileobj(resp, out)
        except OSError as e:
            raise AdbError(f"Download failed: {e}") from e
        dest = APP_DIR.resolve()
        with zipfile.ZipFile(zpath) as zf:
            for member in zf.namelist():
                target = (dest / member).resolve()
                if dest not in target.parents and target != dest:
                    raise AdbError(f"Refusing suspicious path in archive: {member}")
            old = APP_DIR / "platform-tools"
            if old.exists():
                shutil.rmtree(old)
            zf.extractall(dest)
    adb = APP_DIR / "platform-tools" / _exe("adb")
    if not adb.exists():
        raise AdbError("platform-tools archive did not contain adb")
    # zipfile does not keep the executable bit.
    for f in (APP_DIR / "platform-tools").iterdir():
        if f.is_file() and not f.suffix:
            f.chmod(f.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return str(adb)


def parse_devices(output: str) -> list[dict]:
    """Parse `adb devices -l`."""
    devices = []
    for line in output.splitlines():
        line = line.strip()
        if not line or line.startswith("List of devices") or line.startswith("*"):
            continue
        parts = line.split()
        if len(parts) < 2:
            continue
        serial, state = parts[0], parts[1]
        info = {}
        for p in parts[2:]:
            if ":" in p:
                k, v = p.split(":", 1)
                info[k] = v
        wireless = ":" in serial or "._adb-tls-connect" in serial
        devices.append({
            "serial": serial,
            "state": state,  # device | unauthorized | offline | no permissions ...
            "model": info.get("model", "").replace("_", " "),
            "product": info.get("product", ""),
            "device": info.get("device", ""),
            "transport": "wifi" if wireless else "usb",
            "raw": line,
        })
        if state == "no" and len(parts) > 2 and parts[2] == "permissions":
            devices[-1]["state"] = "no permissions"
    return devices


def parse_mdns(output: str) -> list[dict]:
    """Parse `adb mdns services` into connect/pairing endpoints."""
    services = []
    for line in output.splitlines():
        parts = line.split()
        if len(parts) != 3 or "_adb" not in parts[1]:
            continue
        name, kind, addr = parts
        host, _, port = addr.rpartition(":")
        services.append({
            "name": name,
            "kind": "pairing" if "pairing" in kind else "connect",
            "host": host,
            "port": int(port) if port.isdigit() else None,
        })
    return services


class Adb:
    def __init__(self, path: str | None = None):
        self.path = path or find_adb()

    @property
    def available(self) -> bool:
        return bool(self.path)

    def run(self, args: list[str], timeout: float = 30, serial: str | None = None) -> subprocess.CompletedProcess:
        if not self.path:
            raise AdbError("adb not found. Install platform-tools from the Connection page.")
        argv = [self.path]
        if serial:
            check_serial(serial)
            argv += ["-s", serial]
        argv += args
        try:
            return subprocess.run(argv, capture_output=True, text=True, errors="replace", timeout=timeout)
        except subprocess.TimeoutExpired as e:
            raise AdbError(f"adb timed out after {timeout:.0f}s ({' '.join(args[:2])})") from e
        except OSError as e:
            raise AdbError(f"Could not run adb: {e}") from e

    def version(self) -> str:
        out = self.run(["version"], timeout=10).stdout
        m = re.search(r"Android Debug Bridge version ([\d.]+)", out)
        v = re.search(r"Version ([\w.\-]+)", out)
        return (m.group(1) if m else "?") + (f" (platform-tools {v.group(1)})" if v else "")

    def devices(self) -> list[dict]:
        return parse_devices(self.run(["devices", "-l"], timeout=15).stdout)

    def connect(self, host: str, port: int) -> str:
        check_host(host)
        port = check_port(port)
        res = self.run(["connect", f"{host}:{port}"], timeout=20)
        out = (res.stdout + res.stderr).strip()
        if "connected to" not in out:
            raise AdbError(out or "Connection failed")
        return out

    def pair(self, host: str, port: int, code: str) -> str:
        check_host(host)
        port = check_port(port)
        if not PAIR_CODE_RE.match(code or ""):
            raise AdbError("The pairing code is the 6-digit number shown on the Thor.")
        res = self.run(["pair", f"{host}:{port}", code], timeout=30)
        out = (res.stdout + res.stderr).strip()
        if "Successfully paired" not in out:
            raise AdbError(out or "Pairing failed")
        return out

    def disconnect(self, serial: str) -> str:
        check_serial(serial)
        return self.run(["disconnect", serial], timeout=10).stdout.strip()

    def mdns_services(self) -> list[dict]:
        return parse_mdns(self.run(["mdns", "services"], timeout=10).stdout)

    def shell(self, serial: str, command: str, timeout: float = 30) -> str:
        res = self.run(["shell", command], timeout=timeout, serial=serial)
        if res.returncode != 0 and not res.stdout:
            raise AdbError(res.stderr.strip() or f"shell command failed ({res.returncode})")
        return res.stdout

    def push(self, serial: str, local: str, remote: str, timeout: float = 30) -> None:
        res = self.run(["push", local, remote], timeout=timeout, serial=serial)
        if res.returncode != 0:
            raise AdbError(res.stderr.strip() or "adb push failed")

    def exec_out_to_file(self, serial: str, command: str, dest: str, timeout: float = 900) -> int:
        """Run `adb exec-out` (binary-safe stdout, no tty) and stream the output into `dest`. Returns bytes written."""
        if not self.path:
            raise AdbError("adb not found. Install platform-tools from the Connection page.")
        argv = [self.path, "-s", check_serial(serial), "exec-out", command]
        try:
            with open(dest, "wb") as out:
                res = subprocess.run(argv, stdout=out, stderr=subprocess.PIPE, timeout=timeout)
        except subprocess.TimeoutExpired as e:
            raise AdbError(f"adb timed out after {timeout:.0f}s (exec-out)") from e
        except OSError as e:
            raise AdbError(f"Could not run adb: {e}") from e
        if res.returncode != 0:
            raise AdbError(res.stderr.decode(errors="replace").strip() or f"exec-out failed ({res.returncode})")
        return os.path.getsize(dest)


def check_serial(serial: str) -> str:
    if not SERIAL_RE.match(serial or ""):
        raise AdbError("Invalid device serial")
    return serial


def check_host(host: str) -> str:
    if not HOST_RE.match(host or ""):
        raise AdbError("Invalid IP address / host name")
    return host


def check_port(port) -> int:
    try:
        p = int(port)
    except (TypeError, ValueError):
        raise AdbError("Port must be a number") from None
    if not 1 <= p <= 65535:
        raise AdbError("Port must be between 1 and 65535")
    return p
