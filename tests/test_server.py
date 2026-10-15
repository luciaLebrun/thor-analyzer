"""End-to-end tests: real HTTP server + real Adb wrapper + fake adb binary."""

import http.client
import json
import os
import stat
import tempfile
import threading
import unittest
from pathlib import Path

from thoranalyzer.adb import Adb
from thoranalyzer.server import State, make_server

FAKE_ADB = Path(__file__).resolve().parent / "fake_adb.py"


class ServerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        FAKE_ADB.chmod(FAKE_ADB.stat().st_mode | stat.S_IXUSR)
        cls.tmp = tempfile.TemporaryDirectory()
        os.environ["FAKE_ADB_STATE"] = str(Path(cls.tmp.name) / "state.json")
        cls.srv = make_server("127.0.0.1", 0, State(Adb(str(FAKE_ADB))))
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

    def test_static(self):
        st, body, r = self.req("GET", "/", raw=True)
        self.assertEqual(st, 200)
        self.assertIn(b"Thor Analyzer", body)
        self.assertIn("script-src 'self'", r.getheader("Content-Security-Policy"))
        st, body, r = self.req("GET", "/app.js", raw=True)
        self.assertEqual(st, 200)


if __name__ == "__main__":
    unittest.main()
