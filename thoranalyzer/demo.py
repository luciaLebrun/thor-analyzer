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
