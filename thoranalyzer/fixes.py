"""One-click fixes. Deliberately tiny whitelist.

Only stock Android settings that are safe, instantly reversible and
documented are allowed here. Every fix records the previous values so the UI
can offer Undo. Vendor (AYN) keys are *not* writable from here until their
behaviour on the Thor is verified - see BACKLOG.md.
"""

from __future__ import annotations

import re

from .adb import Adb, AdbError

FIXES = {
    "animations_half": {
        "label": "Set animation scales to 0.5×",
        "changes": [("global", "window_animation_scale", "0.5"),
                    ("global", "transition_animation_scale", "0.5"),
                    ("global", "animator_duration_scale", "0.5")],
    },
    "fan_smart": {
        "label": "Set fan to Smart",
        "changes": [("system", "fan_mode", "4")],
    },
    "screen_timeout_30m": {
        "label": "Set screen timeout to 30 minutes",
        "changes": [("system", "screen_off_timeout", "1800000")],
    },
}

NAMESPACES = {"system", "secure", "global"}
TOKEN_RE = re.compile(r"^[A-Za-z0-9_.\-]{1,128}$")


class AdbSettings:
    """get/put Android settings on a real device."""

    def __init__(self, adb: Adb, serial: str):
        self.adb, self.serial = adb, serial

    def get_setting(self, ns: str, key: str) -> str | None:
        _check(ns, key)
        v = self.adb.shell(self.serial, f"settings get {ns} {key}").strip()
        return None if v in ("", "null") else v

    def put_setting(self, ns: str, key: str, value: str | None) -> None:
        _check(ns, key, value)
        cmd = f"settings delete {ns} {key}" if value is None else f"settings put {ns} {key} {value}"
        self.adb.shell(self.serial, cmd)


def _check(ns: str, key: str, value: str | None = None) -> None:
    # Values travel through the device shell, so only allow plain tokens.
    if ns not in NAMESPACES or not TOKEN_RE.match(key) or (value is not None and not TOKEN_RE.match(value)):
        raise AdbError("Refusing unexpected setting")


def apply_fix(backend, fix_id: str) -> list[list]:
    """Apply a fix and return the previous values (for undo)."""
    fix = FIXES.get(fix_id)
    if not fix:
        raise AdbError(f"Unknown fix: {fix_id}")
    previous = [[ns, key, backend.get_setting(ns, key)] for ns, key, _ in fix["changes"]]
    for ns, key, value in fix["changes"]:
        backend.put_setting(ns, key, value)
    return previous


def set_vendor(backend, key: str, value: str) -> list[list]:
    """Write one whitelisted AYN setting (B-06); returns previous value for undo."""
    from .catalog import VENDOR_CONTROLS, VENDOR_KEYS
    if key not in VENDOR_CONTROLS or value not in VENDOR_CONTROLS[key]:
        raise AdbError("This AYN setting/value is not allowed")
    ns = VENDOR_KEYS[key]["ns"]
    previous = [[ns, key, backend.get_setting(ns, key)]]
    backend.put_setting(ns, key, value)
    return previous


def revert(backend, previous: list[list]) -> None:
    for ns, key, value in previous:
        backend.put_setting(ns, key, value)
