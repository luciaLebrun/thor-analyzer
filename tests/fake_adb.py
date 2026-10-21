#!/usr/bin/env python3
"""Stand-in for the real adb binary, used by the test-suite.

It emulates one USB Thor (serial FAKE123) whose scan output is the demo
fixture, plus an 'unauthorized' device. Settings writes persist in a JSON
file pointed to by FAKE_ADB_STATE so fix/undo round-trips can be tested.

Backup tests set FAKE_ROOT to a temp folder that plays the console's "/":
pushed files land there, and the backup/restore scripts run on the host with
their device paths re-rooted ($R, /data/local/tmp). FAKE_RUNNING lists
packages that `pidof` should report as running.

Installer tests: `install -r <apk>` prints FAKE_INSTALL_OUTPUT (default
"Success") and, on success, records FAKE_INSTALL_VERSION for the package
given in FAKE_INSTALL_PACKAGE; `dumpsys package <pkg>` reports it.
"""

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

FIXTURE = Path(__file__).resolve().parent.parent / "fixtures" / "demo_thor.txt"
STATE = Path(os.environ.get("FAKE_ADB_STATE", "/tmp/fake-adb-state.json"))


def load():
    try:
        return json.loads(STATE.read_text())
    except (OSError, ValueError):
        return {}


def save(d):
    STATE.write_text(json.dumps(d))


def device_script(cmd):
    """Re-root a backup/restore script so it runs against FAKE_ROOT on the host."""
    root = os.environ["FAKE_ROOT"]
    cmd = cmd.replace('R=""', f'R="{root}"').replace("/data/local/tmp", f"{root}/data/local/tmp")
    running = os.environ.get("FAKE_RUNNING", "").split()
    fake_pidof = "pidof() { case \" %s \" in *\" $1 \"*) echo 4242;; *) return 1;; esac; }\n" % " ".join(running)
    return fake_pidof + cmd


def main(argv):
    serial = None
    if argv[:1] == ["-s"]:
        serial, argv = argv[1], argv[2:]
    cmd = argv[0] if argv else ""
    if cmd == "version":
        print("Android Debug Bridge version 1.0.41\nVersion 36.0.0-fake\nInstalled as /fake/adb")
        return 0
    if cmd == "devices":
        print("List of devices attached")
        print("FAKE123                device usb:1-4 product:thor model:AYN_Thor device:thor transport_id:1")
        print("UNAUTH9                unauthorized usb:1-5 transport_id:2")
        return 0
    if cmd == "connect":
        print(f"connected to {argv[1]}")
        return 0
    if cmd == "pair":
        if argv[2] != "123456":
            print("Failed: Wrong password or connection was dropped.")
            return 1
        print(f"Successfully paired to {argv[1]} [guid=adb-FAKE]")
        return 0
    if cmd == "disconnect":
        print(f"disconnected {argv[1]}")
        return 0
    if cmd == "mdns":
        print("List of discovered mdns services")
        print("adb-FAKE123-abc\t_adb-tls-connect._tcp\t192.168.0.50:41235")
        print("adb-FAKE123-abc\t_adb-tls-pairing._tcp\t192.168.0.50:37199")
        return 0
    if cmd == "push":
        if os.environ.get("FAKE_ROOT"):
            dest = Path(os.environ["FAKE_ROOT"] + argv[2])
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(argv[1], dest)
        print(f"{argv[1]}: 1 file pushed.")
        return 0
    if cmd == "install":
        out = os.environ.get("FAKE_INSTALL_OUTPUT", "Performing Streamed Install\nSuccess")
        print(out)
        if "Success" in out and os.environ.get("FAKE_INSTALL_PACKAGE"):
            state = load()
            state[f"pkg/{os.environ['FAKE_INSTALL_PACKAGE']}"] = os.environ.get("FAKE_INSTALL_VERSION", "9.9.9")
            save(state)
        return 0 if "Success" in out else 1
    if cmd == "exec-out" and os.environ.get("FAKE_ROOT"):
        res = subprocess.run(["sh", "-c", device_script(argv[1])], stdout=subprocess.PIPE)
        sys.stdout.buffer.write(res.stdout)
        return res.returncode
    if cmd == "shell":
        line = argv[1]
        state = load()
        m = re.match(r"settings get (\w+) (\S+)$", line)
        if m:
            print(state.get(f"{m.group(1)}/{m.group(2)}", "null"))
            return 0
        m = re.match(r"settings put (\w+) (\S+) (\S+)$", line)
        if m:
            state[f"{m.group(1)}/{m.group(2)}"] = m.group(3)
            save(state)
            return 0
        m = re.match(r"settings delete (\w+) (\S+)$", line)
        if m:
            state.pop(f"{m.group(1)}/{m.group(2)}", None)
            save(state)
            return 0
        m = re.match(r"dumpsys package ([\w.]+) ", line)
        if m:
            version = load().get(f"pkg/{m.group(1)}", "2.6.1")
            print(f"    versionCode=100 minSdk=26 targetSdk=34\n    versionName={version}\n    firstInstallTime=2025-11-02 14:12:40")
            return 0
        if line.startswith("sh /data/local/tmp/thor-backup.sh") and os.environ.get("FAKE_ROOT"):
            script = Path(os.environ["FAKE_ROOT"] + "/data/local/tmp/thor-backup.sh")
            res = subprocess.run(["sh", "-c", device_script(script.read_text())], capture_output=True, text=True)
            script.unlink()
            sys.stdout.write(res.stdout)
            return 0
        if line.startswith("sh /data/local/tmp/thor-analyzer-scan.sh"):
            text = FIXTURE.read_text()
            for key, value in state.items():  # reflect writes in the next scan
                ns, k = key.split("/", 1)
                text = re.sub(rf"(?m)^{re.escape(k)}=.*$", f"{k}={value}", text)
            sys.stdout.write(text)
            return 0
        print(f"/system/bin/sh: {line}: not found", file=sys.stderr)
        return 127
    print(f"fake adb: unsupported {argv}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
