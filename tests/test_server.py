"""End-to-end tests: real HTTP server + real Adb wrapper + fake adb binary."""

import http.client
import io
import json
import os
import stat
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

from thoranalyzer.adb import Adb
from thoranalyzer.server import State, make_server
from thoranalyzer.updates import Cache

FAKE_ADB = Path(__file__).resolve().parent / "fake_adb.py"


class ServerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        FAKE_ADB.chmod(FAKE_ADB.stat().st_mode | stat.S_IXUSR)
        cls.tmp = tempfile.TemporaryDirectory()
        os.environ["FAKE_ADB_STATE"] = str(Path(cls.tmp.name) / "state.json")
        fake_get = lambda url, token=None: {"tag_name": "v9.9.9", "html_url": "https://example/r", "published_at": "2026-10-01T00:00:00Z"}
        cls.backups = Path(cls.tmp.name) / "backups"
        cls.srv = make_server("127.0.0.1", 0, State(Adb(str(FAKE_ADB)), update_get=fake_get, update_cache=Cache(None),
                                                    backup_root=cls.backups))
        cls.port = cls.srv.server_address[1]
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()
        cls.tmp.cleanup()

    def req(self, method, path, body=None, headers=None, raw=False):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)
        h = {"Host": f"127.0.0.1:{self.port}"}
        if body is not None:
            h["Content-Type"] = "application/json"
            body = json.dumps(body)
        h.update(headers or {})
        conn.request(method, path, body=body, headers=h)
        r = conn.getresponse()
        data = r.read()
        conn.close()
        return r.status, (data if raw else json.loads(data or b"{}")), r

    def test_status_and_devices(self):
        st, data, _ = self.req("GET", "/api/status")
        self.assertEqual(st, 200)
        self.assertIn("1.0.41", data["adb"]["version"])
        st, data, _ = self.req("GET", "/api/devices")
        self.assertEqual([d["state"] for d in data["devices"]], ["device", "unauthorized"])

    def test_scan_real_path(self):
        st, data, _ = self.req("POST", "/api/scan", {"serial": "FAKE123"})
        self.assertEqual(st, 200, data)
        self.assertEqual(data["snapshot"]["hardware"]["variant"], "Pro")
        self.assertFalse(data["demo"])

    def test_scan_unauthorized_explains(self):
        st, data, _ = self.req("POST", "/api/scan", {"serial": "UNAUTH9"})
        self.assertEqual(st, 400)
        self.assertIn("Accept the USB debugging prompt", data["error"])

    def test_scan_unknown_device(self):
        st, data, _ = self.req("POST", "/api/scan", {"serial": "NOPE"})
        self.assertEqual(st, 400)

    def test_fix_and_undo_roundtrip(self):
        st, data, _ = self.req("POST", "/api/fix", {"serial": "FAKE123", "fix_id": "animations_half"})
        self.assertEqual(st, 200, data)
        f = {x["id"]: x for x in data["analysis"]["findings"]}
        self.assertEqual(f["animations"]["status"], "pass")
        self.assertIn("animations_half", data["undo_available"])
        st, data, _ = self.req("POST", "/api/undo", {"serial": "FAKE123", "fix_id": "animations_half"})
        self.assertEqual(st, 200, data)
        state = json.loads(Path(os.environ["FAKE_ADB_STATE"]).read_text())
        self.assertNotIn("global/window_animation_scale", state)  # previous value was unset -> deleted

    def test_demo_fix_and_reset(self):
        st, data, _ = self.req("POST", "/api/fix", {"serial": "demo", "fix_id": "screen_timeout_30m"})
        self.assertEqual(st, 200, data)
        f = {x["id"]: x for x in data["analysis"]["findings"]}
        self.assertEqual(f["screen_timeout"]["current"], "30 min")
        self.req("POST", "/api/demo/reset", {})
        st, data, _ = self.req("POST", "/api/scan", {"serial": "demo"})
        f = {x["id"]: x for x in data["analysis"]["findings"]}
        self.assertEqual(f["screen_timeout"]["current"], "2 min")

    def test_unknown_fix_rejected(self):
        st, data, _ = self.req("POST", "/api/fix", {"serial": "demo", "fix_id": "rm_rf"})
        self.assertEqual(st, 400)

    def test_pair_and_connect(self):
        st, data, _ = self.req("POST", "/api/pair", {"host": "192.168.0.50", "port": 37199, "code": "123456"})
        self.assertEqual(st, 200, data)
        st, data, _ = self.req("POST", "/api/pair", {"host": "192.168.0.50", "port": 37199, "code": "000000"})
        self.assertEqual(st, 400)
        st, data, _ = self.req("POST", "/api/pair", {"host": "192.168.0.50", "port": 37199, "code": "12ab"})
        self.assertEqual(st, 400)
        self.assertIn("6-digit", data["error"])
        st, data, _ = self.req("POST", "/api/connect", {"host": "192.168.0.50; rm -rf /", "port": 1})
        self.assertEqual(st, 400)
        st, data, _ = self.req("POST", "/api/connect", {"host": "192.168.0.50", "port": 41235})
        self.assertEqual(st, 200, data)

    def test_mdns(self):
        st, data, _ = self.req("GET", "/api/mdns")
        self.assertEqual(len(data["services"]), 2)

    def test_reports(self):
        self.req("POST", "/api/scan", {"serial": "demo"})
        st, body, r = self.req("GET", "/api/report.md?serial=demo", raw=True)
        self.assertEqual(st, 200)
        self.assertIn(b"Optimisation score", body)
        self.assertIn("attachment", r.getheader("Content-Disposition"))
        st, _, _ = self.req("GET", "/api/report.md?serial=never-scanned", raw=True)
        self.assertEqual(st, 404)

    def test_security_guards(self):
        st, _, _ = self.req("GET", "/api/status", headers={"Host": "evil.example:80"})
        self.assertEqual(st, 403)
        st, _, _ = self.req("POST", "/api/scan", body=None, headers={"Content-Type": "text/plain"})
        self.assertEqual(st, 400)
        st, _, _ = self.req("GET", "/../thoranalyzer/server.py", raw=True)
        self.assertEqual(st, 404)
        st, _, _ = self.req("GET", "/%2e%2e/thor_analyzer.py", raw=True)
        self.assertEqual(st, 404)

    def test_updates_endpoint(self):
        st, data, _ = self.req("GET", "/api/updates?serial=never-scanned")
        self.assertEqual(st, 404)
        self.req("POST", "/api/scan", {"serial": "demo"})
        st, data, _ = self.req("GET", "/api/updates?serial=demo")
        self.assertEqual(st, 200, data)
        rows = {r["package"]: r for r in data["rows"]}
        self.assertEqual(rows["org.ppsspp.ppsspp"]["status"], "store")       # demo PPSSPP came from the Play Store
        self.assertEqual(rows["com.retroarch.aarch64"]["status"], "update")  # 1.21.0 < 9.9.9
        st, body, _ = self.req("GET", "/api/report.md?serial=demo", raw=True)
        self.assertIn(b"## Updates", body)

    def test_vendor_controls_demo(self):
        self.req("POST", "/api/demo/reset", {})
        st, data, _ = self.req("POST", "/api/vendor", {"serial": "demo", "key": "fan_mode", "value": "5"})
        self.assertEqual(st, 200, data)
        ctl = {c["key"]: c["value"] for c in data["analysis"]["vendor_controls"]}
        self.assertEqual(ctl["fan_mode"], "5")
        self.assertEqual(data["analysis"]["ayn_hw"]["fan_rpm"], 8700)
        self.assertIn("vendor:fan_mode", data["undo_available"])
        st, data, _ = self.req("POST", "/api/undo", {"serial": "demo", "fix_id": "vendor:fan_mode"})
        self.assertEqual({c["key"]: c["value"] for c in data["analysis"]["vendor_controls"]}["fan_mode"], "4")
        self.req("POST", "/api/demo/reset", {})

    def test_charge_limit_control_demo(self):
        self.req("POST", "/api/demo/reset", {})
        st, data, _ = self.req("POST", "/api/vendor", {"serial": "demo", "key": "percent_80_charge_limit", "value": "1"})
        self.assertEqual(st, 200, data)
        f = {x["id"]: x for x in data["analysis"]["findings"]}
        self.assertEqual(f["charge_limit"]["status"], "pass")
        self.assertIn("kernel: active", f["charge_limit"]["current"])
        self.assertFalse(f["charge_limit"]["inferred"])
        self.req("POST", "/api/demo/reset", {})

    def test_fan_reference_control_demo(self):
        self.req("POST", "/api/demo/reset", {})
        st, data, _ = self.req("POST", "/api/vendor", {"serial": "demo", "key": "fan_thermal_management_area", "value": "GPU"})
        self.assertEqual(st, 200, data)
        f = {x["id"]: x for x in data["analysis"]["findings"]}
        self.assertEqual(f["fan_reference"]["current"], "GPU temperature")
        st, data, _ = self.req("POST", "/api/undo", {"serial": "demo", "fix_id": "vendor:fan_thermal_management_area"})
        self.assertEqual({c["key"]: c["value"] for c in data["analysis"]["vendor_controls"]}["fan_thermal_management_area"], "CPU")
        self.req("POST", "/api/demo/reset", {})

    def test_vendor_whitelist(self):
        for body in ({"key": "fan_mode", "value": "3"}, {"key": "screen_off_timeout", "value": "1"},
                     {"key": "fan_mode", "value": "4; reboot"}, {"key": "fan_thermal_management_area", "value": "BATTERY"}):
            st, data, _ = self.req("POST", "/api/vendor", {"serial": "demo", **body})
            self.assertEqual(st, 400, body)

    def test_vendor_real_path(self):
        st, data, _ = self.req("POST", "/api/vendor", {"serial": "FAKE123", "key": "performance_mode", "value": "2"})
        self.assertEqual(st, 200, data)
        self.assertEqual({c["key"]: c["value"] for c in data["analysis"]["vendor_controls"]}["performance_mode"], "2")
        self.req("POST", "/api/undo", {"serial": "FAKE123", "fix_id": "vendor:performance_mode"})

    def test_backup_api_guards(self):
        st, data, _ = self.req("GET", "/api/backup/list")
        self.assertEqual((st, data["backups"], data["dir"]), (200, [], str(self.backups)))
        self.req("POST", "/api/scan", {"serial": "demo"})
        st, data, _ = self.req("POST", "/api/backup/plan", {"serial": "demo"})
        self.assertEqual(st, 400)
        self.assertIn("real console", data["error"])
        st, data, _ = self.req("POST", "/api/backup/run", {"serial": "NOPE"})
        self.assertEqual((st, data["error"]), (400, "Run a scan first"))
        self.req("POST", "/api/scan", {"serial": "FAKE123"})
        st, data, _ = self.req("POST", "/api/backup/restore", {"serial": "FAKE123", "file": "x.tar.gz", "sources": "retroarch"})
        self.assertEqual(st, 400)

    def test_backup_run_over_http(self):
        with tempfile.TemporaryDirectory() as root:
            save = Path(root) / "sdcard/Android/data/com.armsx2/files/memcards/mcd001.ps2"
            save.parent.mkdir(parents=True)
            save.write_bytes(b"memcard")
            (Path(root) / "data/local/tmp").mkdir(parents=True)
            with mock.patch.dict(os.environ, {"FAKE_ROOT": root}):
                self.req("POST", "/api/scan", {"serial": "FAKE123"})
                st, data, _ = self.req("POST", "/api/backup/run", {"serial": "FAKE123"})
                self.assertEqual(st, 200, data)
                self.assertEqual(data["files"], 1)
        st, data, _ = self.req("GET", "/api/backup/list")
        self.assertEqual(data["backups"][0]["sources"][0]["id"], "armsx2")

    def test_static(self):
        st, body, r = self.req("GET", "/", raw=True)
        self.assertEqual(st, 200)
        self.assertIn(b"Thor Analyzer", body)
        self.assertIn("script-src 'self'", r.getheader("Content-Security-Policy"))
        st, body, r = self.req("GET", "/app.js", raw=True)
        self.assertEqual(st, 200)


class InstallApiTest(unittest.TestCase):
    """B-25 over HTTP: prepare -> install job -> done, with a fake release, download and adb."""

    @classmethod
    def setUpClass(cls):
        from tests.apkfactory import apk
        FAKE_ADB.chmod(FAKE_ADB.stat().st_mode | stat.S_IXUSR)
        cls.tmp = tempfile.TemporaryDirectory()
        cls.env = mock.patch.dict(os.environ, {"FAKE_ADB_STATE": str(Path(cls.tmp.name) / "state.json"),
                                               "FAKE_INSTALL_PACKAGE": "xyz.aethersx2.android", "FAKE_INSTALL_VERSION": "v2.3n"})
        cls.env.start()
        cls.apk = apk("xyz.aethersx2.android", 4300, "v2.3n")
        release = {"tag_name": "2.3n", "html_url": "https://github.com/Trixarian/NetherSX2-patch/releases/tag/2.3n",
                   "assets": [{"name": "NetherSX2-v2.3n-4300.apk", "size": len(cls.apk),
                               "browser_download_url": "https://github.com/Trixarian/NetherSX2-patch/releases/download/2.3n/NetherSX2-v2.3n-4300.apk"}]}

        class Resp(io.BytesIO):
            headers = {"Content-Length": str(len(cls.apk))}
            geturl = lambda self: "https://release-assets.githubusercontent.com/x"
            __enter__ = lambda self: self
            __exit__ = lambda self, *a: False

        cache_dir = mock.patch("thoranalyzer.installer.CACHE_DIR", Path(cls.tmp.name) / "apk-cache")
        cache_dir.start()
        cls.addClassCleanup(cache_dir.stop)
        state = State(Adb(str(FAKE_ADB)), update_get=lambda url, token=None: release, update_cache=Cache(None),
                      download_opener=lambda req, timeout=None: Resp(cls.apk))
        cls.srv = make_server("127.0.0.1", 0, state)
        cls.port = cls.srv.server_address[1]
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()
        cls.env.stop()
        cls.tmp.cleanup()

    req = ServerTest.req

    def test_prepare_and_install(self):
        self.req("POST", "/api/scan", {"serial": "FAKE123"})
        st, info, _ = self.req("POST", "/api/install/prepare", {"serial": "FAKE123", "package": "xyz.aethersx2.android"})
        self.assertEqual(st, 200, info)
        self.assertEqual((info["file"], info["host"], info["installed"]), ("NetherSX2-v2.3n-4300.apk", "github.com", "v2.2n"))
        st, job, _ = self.req("POST", "/api/install", {"serial": "FAKE123", "package": "xyz.aethersx2.android"})
        self.assertEqual(st, 200, job)
        for _ in range(100):
            _, data, _ = self.req("GET", "/api/install/status?serial=FAKE123")
            job = data["jobs"][0]
            if job["phase"] in ("done", "error"):
                break
            time.sleep(0.05)
        self.assertEqual(job["phase"], "done", job)
        self.assertEqual(job["result"]["version"], "v2.3n")
        self.assertTrue(job["result"]["data_kept"])
        self.assertEqual(list((Path(self.tmp.name) / "apk-cache").iterdir()), [])  # APK removed afterwards

    def test_guards(self):
        st, data, _ = self.req("POST", "/api/install", {"serial": "demo", "package": "xyz.aethersx2.android"})
        self.assertEqual((st, data["error"]), (400, "Installing updates needs a real console."))
        self.req("POST", "/api/scan", {"serial": "FAKE123"})
        for pkg in ("com.android.chrome", "com.github.stenzek.duckstation", "x; reboot"):
            st, data, _ = self.req("POST", "/api/install/prepare", {"serial": "FAKE123", "package": pkg})
            self.assertEqual(st, 400, pkg)


if __name__ == "__main__":
    unittest.main()
