"""Collect raw data from the console in a single round-trip.

We push one small shell script to /data/local/tmp, run it, and delete it.
Each section of its output starts with a `@@@THOR:<name>@@@` marker so the
parsers can work on clean, independent chunks. The script is read-only: it
only runs getprop / settings list / dumpsys / pm list / find / stat.
"""

from __future__ import annotations

import os
import re
import tempfile

from . import emuconfig, storage
from .adb import Adb

REMOTE_PATH = "/data/local/tmp/thor-analyzer-scan.sh"
MARKER_RE = re.compile(r"^@@@THOR:([a-z0-9_]+)@@@$", re.M)

SCAN_SCRIPT = r"""
s() { echo "@@@THOR:$1@@@"; }
s props; getprop
s settings_system; settings list system
s settings_secure; settings list secure
s settings_global; settings list global
s meminfo; head -n 3 /proc/meminfo
s cpuinfo; grep -E '^(Hardware|CPU part)' /proc/cpuinfo | sort | uniq -c
s cpufreq
for p in /sys/devices/system/cpu/cpufreq/policy*; do
  echo "$(basename $p)|$(cat $p/related_cpus 2>/dev/null)|$(cat $p/scaling_governor 2>/dev/null)|$(cat $p/cpuinfo_max_freq 2>/dev/null)|$(cat $p/scaling_max_freq 2>/dev/null)|$(cat $p/scaling_cur_freq 2>/dev/null)"
done
s uname; uname -a
s uptime; cat /proc/uptime
s df; df -k 2>/dev/null
s volumes; sm list-volumes all 2>/dev/null
s battery; dumpsys battery
s battery_sysfs
for f in cycle_count charge_full charge_full_design health capacity; do
  echo "$f=$(cat /sys/class/power_supply/battery/$f 2>/dev/null)"
done
s displays; dumpsys display | grep -E 'DisplayDeviceInfo\{' | sort -u
s gpu; dumpsys SurfaceFlinger | grep -m 1 -E '^GLES'
s thermal; dumpsys thermalservice | grep -E 'Thermal Status|Temperature\{|HAL Ready' | head -n 80
s thermal_zones
for z in /sys/class/thermal/thermal_zone*; do
  t=$(cat $z/temp 2>/dev/null) || continue
  echo "$(cat $z/type 2>/dev/null)|$t"
done
s packages_3p; pm list packages -3 -i
s packages_disabled; pm list packages -d
s packages_system_count; pm list packages -s | wc -l
s package_details
dumpsys package packages | grep -E '^  Package \[|versionName=|versionCode=|firstInstallTime=|lastUpdateTime=|installerPackageName='
s home; cmd package resolve-activity --brief -a android.intent.action.MAIN -c android.intent.category.HOME 2>/dev/null | tail -n 1
s lockscreen; locksettings get-disabled 2>&1 | head -n 1
s roms
for base in /sdcard /storage/*; do
  case "$base" in /storage/emulated|/storage/self) continue;; esac
  for name in $(ls "$base" 2>/dev/null); do
    case "$name" in
      [Rr][Oo][Mm][Ss])
        echo "ROOT|$base/$name"
        find "$base/$name" -maxdepth 6 -type f -exec stat -c 'F|%s|%n' {} + 2>/dev/null | head -n 20000
        ;;
    esac
  done
done
s ayn_hw
for f in speed duty period state; do echo "fan_$f=$(cat /sys/class/gpio5_pwm2/$f 2>/dev/null)"; done
echo "gpu_min_mhz=$(cat /sys/class/kgsl/kgsl-3d0/min_clock_mhz 2>/dev/null)"
echo "gpu_max_mhz=$(cat /sys/class/kgsl/kgsl-3d0/max_clock_mhz 2>/dev/null)"
echo "perf_prop=$(getprop persist.vendor.debug.mode)"
echo "charge_limit_kernel=$(cat /sys/class/qcom-battery/limit_capacity_charge 2>/dev/null)"
@@STORAGE@@
s emu_configs
@@EMU_CONFIGS@@
s end
"""


def build_script() -> str:
    return (SCAN_SCRIPT.replace("@@EMU_CONFIGS@@", emuconfig.scan_script())
            .replace("@@STORAGE@@", storage.scan_section().strip()))


def split_sections(text: str) -> dict[str, str]:
    """Split marker-delimited script output into {section: body}."""
    sections: dict[str, str] = {}
    matches = list(MARKER_RE.finditer(text))
    for i, m in enumerate(matches):
        start = m.end() + 1
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        sections[m.group(1)] = text[start:end].rstrip("\n")
    sections.pop("end", None)
    return sections


def collect(adb: Adb, serial: str) -> dict[str, str]:
    """Run the scan script on the device and return the raw sections."""
    fd, local = tempfile.mkstemp(suffix=".sh", prefix="thor-scan-")
    try:
        with os.fdopen(fd, "w", newline="\n") as f:
            f.write(build_script())
        adb.push(serial, local, REMOTE_PATH)
        out = adb.shell(serial, f"sh {REMOTE_PATH}; rm -f {REMOTE_PATH}", timeout=120)
    finally:
        os.unlink(local)
    return split_sections(out)
