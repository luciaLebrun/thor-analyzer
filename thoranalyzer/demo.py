"""Demo device: a synthetic AYN Thor Pro so the app can be explored without hardware.

Values in fixtures/demo_thor.txt are invented for illustration (including the
firmware property naming) - they are not a capture from a real console.
"""

from __future__ import annotations

from pathlib import Path

from .collector import split_sections

DEMO_SERIAL = "demo"
FIXTURE = Path(__file__).resolve().parent.parent / "fixtures" / "demo_thor.txt"


class DemoDevice:
    def __init__(self):
        self.reset()

    def reset(self):
        self.raw = split_sections(FIXTURE.read_text(encoding="utf-8"))

    def collect(self) -> dict[str, str]:
        return dict(self.raw)

    def describe(self) -> dict:
        return {"serial": DEMO_SERIAL, "state": "device", "model": "AYN Thor (demo data)",
                "product": "thor", "device": "thor", "transport": "demo", "raw": ""}

    # Settings writes for one-click fixes, applied to the fixture text.
    def get_setting(self, ns: str, key: str) -> str | None:
        for line in self.raw.get(f"settings_{ns}", "").splitlines():
            if line.startswith(key + "="):
                return line.split("=", 1)[1]
        return None

    def put_setting(self, ns: str, key: str, value: str | None) -> None:
        section = f"settings_{ns}"
        lines = [l for l in self.raw.get(section, "").splitlines() if not l.startswith(key + "=")]
        if value is not None:
            lines.append(f"{key}={value}")
        self.raw[section] = "\n".join(lines)
        self._simulate_hardware(key, value)

    # Mimic what AYN's service does on a real Thor. Measured 2026-10-15: fan Smart 4500 RPM /
    # Sport 8700 RPM, GPU floor Standard 401 / High 615 MHz. Quiet and Performance are estimates.
    FAN = {"0": ("0", "0"), "1": ("2900", "6000"), "4": ("4500", "10000"), "5": ("8700", "25000")}
    GPU_FLOOR = {"0": "401", "1": "540", "2": "615"}

    def _simulate_hardware(self, key: str, value: str | None) -> None:
        hw = dict(l.split("=", 1) for l in self.raw.get("ayn_hw", "").splitlines() if "=" in l)
        if key == "fan_mode" and value in self.FAN:
            hw["fan_speed"], hw["fan_duty"] = self.FAN[value]
            hw["fan_state"] = "0" if value == "0" else "1"
        elif key == "performance_mode" and value in self.GPU_FLOOR:
            hw["gpu_min_mhz"], hw["perf_prop"] = self.GPU_FLOOR[value], value
        elif key == "percent_80_charge_limit" and value in ("0", "1"):
            hw["charge_limit_kernel"] = value
        else:
            return
        self.raw["ayn_hw"] = "\n".join(f"{k}={v}" for k, v in hw.items())
