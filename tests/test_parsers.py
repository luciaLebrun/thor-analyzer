import unittest
from pathlib import Path

from thoranalyzer import parsers
from thoranalyzer.adb import parse_devices, parse_mdns
from thoranalyzer.collector import split_sections

FIXTURE = Path(__file__).resolve().parent.parent / "fixtures" / "demo_thor.txt"


class DemoSnapshotTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = split_sections(FIXTURE.read_text())
        cls.s = parsers.parse_all(cls.raw)

    def test_sections_split(self):
        self.assertIn("props", self.raw)
        self.assertIn("roms", self.raw)
        self.assertNotIn("end", self.raw)
        self.assertFalse(self.raw["props"].startswith("@@@"))

    def test_identity(self):
        i = self.s["identity"]
        self.assertEqual(i["model"], "AYN Thor")
        self.assertEqual(i["android"], "13")
        self.assertEqual(i["sdk"], 33)
        self.assertEqual(i["firmware_version"], "1.0.0.360")

    def test_hardware_variant(self):
        hw = self.s["hardware"]
        self.assertEqual(hw["soc_model"], "SM8550")
        self.assertEqual(hw["soc_name"], "Snapdragon 8 Gen 2")
        self.assertEqual(hw["ram_gb"], 12)
        self.assertEqual(hw["variant"], "Pro")
        self.assertEqual(len(hw["cpu"]), 3)
        self.assertEqual(hw["cpu"][2]["cap_mhz"], 2803)
        self.assertEqual(hw["gpu"]["renderer"], "Adreno (TM) 740")
        self.assertEqual(hw["gpu"]["driver"], "0676.42")

    def test_displays(self):
        d = self.s["displays"]
        self.assertEqual(len(d), 2)
        self.assertEqual((d[0]["fps"], d[1]["fps"]), (120, 60))
        self.assertEqual(d[0]["supported_fps"], [60, 120])

    def test_battery_and_thermal(self):
        b = self.s["battery"]
        self.assertEqual(b["level"], 81)
        self.assertEqual(b["health"], "Good")
        self.assertEqual(b["soh_pct"], 96)
        self.assertAlmostEqual(b["temperature_c"], 33.6)
        self.assertEqual(b["plugged"], ["USB"])
        t = self.s["thermal"]
        self.assertEqual(t["status"], 0)
        self.assertEqual(len(t["temps"]), 4)  # duplicate cpu-1-0 removed

    def test_storage(self):
        st = self.s["storage"]
        self.assertEqual(st["data"]["mount"], "/data")
        self.assertTrue(st["sd_card"])
        self.assertEqual(st["external"][0]["uuid"], "6A2B-1C3D")
        self.assertEqual(st["data_tier_gb"], 256)

    def test_apps(self):
        apps = {a["package"]: a for a in self.s["apps"]}
        self.assertEqual(len(apps), 13)
        self.assertEqual(apps["com.retroarch.aarch64"]["version_name"], "1.21.0")
        self.assertEqual(apps["com.retroarch.aarch64"]["installer"], "dev.imranr.obtainium")
        self.assertEqual(self.s["home"], "com.ayn.launcher")
        self.assertIs(self.s["lockscreen_disabled"], False)
        self.assertEqual(self.s["system_package_count"], 287)

    def test_library(self):
        lib = self.s["library"]
        self.assertEqual(lib["roots"][0]["path"], "/storage/6A2B-1C3D/ROMs")
        nds = lib["systems"]["nds"]
        self.assertEqual(nds["files"], 6)  # systeminfo.txt ignored
        self.assertEqual(nds["exts"]["nds"], 5)
        self.assertEqual(lib["systems"]["n3ds"]["exts"]["3ds"], 2)
        self.assertEqual(lib["systems"]["psx"]["files"], 3)
        self.assertEqual(lib["systems"]["psx"]["games"], 2)  # .cue sheet is not a game
        self.assertEqual(lib["systems"]["bios"]["games"], 0)
        self.assertEqual(lib["bios_files"], ["scph1001.bin"])

    def test_settings(self):
        self.assertEqual(self.s["settings"]["system"]["fan_mode"], "4")
        self.assertEqual(self.s["settings"]["global"]["window_animation_scale"], "1.0")


class EdgeCaseTest(unittest.TestCase):
    def test_empty_everything(self):
        s = parsers.parse_all({})
        self.assertEqual(s["apps"], [])
        self.assertIsNone(s["hardware"]["variant"])
        self.assertEqual(s["library"]["roots"], [])
        self.assertIsNone(s["battery"]["level"])

    def test_lite_variant(self):
        self.assertEqual(parsers.guess_variant("SM8250", 8, 128), "Lite")
        self.assertEqual(parsers.guess_variant("SM8550", 16, 1024), "Max")
        self.assertEqual(parsers.guess_variant("SM8550", 8, 128), "Base")
        self.assertIsNone(parsers.guess_variant("SM8650", 12, 256))

    def test_ram_tiers(self):
        self.assertEqual(parsers.ram_tier_gb(7_600_000), 8)
        self.assertEqual(parsers.ram_tier_gb(15_500_000), 16)
        self.assertIsNone(parsers.ram_tier_gb(None))

    def test_firmware_prefers_ota_prop(self):
        fw, key = parsers.find_firmware_version({
            "ro.build.display.id": "TKQ1.221114.001 1.2.3.4",
            "ro.build.thor.ota.version": "1.0.0.377",
        })
        self.assertEqual((fw, key), ("1.0.0.377", "ro.build.thor.ota.version"))

    def test_firmware_absent(self):
        self.assertEqual(parsers.find_firmware_version({"ro.build.display.id": "TKQ1.221114.001"}), (None, None))

    def test_roms_case_and_loose_files(self):
        out = parsers.parse_roms("ROOT|/sdcard/roms\nF|10|/sdcard/roms/readme.txt\nF|20|/sdcard/roms/PS2/game.ISO\nF|x|/sdcard/roms/psx/a.bin")
        self.assertEqual(out["roots"][0]["files"], 3)
        self.assertEqual(out["systems"]["ps2"]["exts"], {"iso": 1})
        self.assertEqual(out["systems"]["psx"]["bytes"], 0)

    def test_package_details_first_entry_wins(self):
        d = parsers.parse_package_details(
            "  Package [a.b] (1):\n    versionName=2.0\n  Package [a.b] (2):\n    versionName=1.0\n")
        self.assertEqual(d["a.b"]["version_name"], "2.0")

    def test_home_none(self):
        self.assertIsNone(parsers.parse_home("No activity found"))


class AdbParsingTest(unittest.TestCase):
    def test_devices(self):
        out = ("List of devices attached\n"
               "ABC123  device usb:1-4 product:thor model:AYN_Thor device:thor transport_id:1\n"
               "192.168.0.50:41235  device product:thor model:AYN_Thor transport_id:3\n"
               "XYZ  unauthorized usb:1-5 transport_id:2\n"
               "QQQ  no permissions (missing udev rules? user is in the plugdev group); see [http://developer.android.com/tools/device.html] usb:1-6\n"
               "* daemon started successfully\n")
        d = parse_devices(out)
        self.assertEqual([x["state"] for x in d], ["device", "device", "unauthorized", "no permissions"])
        self.assertEqual(d[0]["model"], "AYN Thor")
        self.assertEqual(d[1]["transport"], "wifi")
        self.assertEqual(d[0]["transport"], "usb")

    def test_mdns(self):
        out = ("List of discovered mdns services\n"
               "adb-X-abc\t_adb-tls-connect._tcp\t192.168.0.50:41235\n"
               "adb-X-abc\t_adb-tls-pairing._tcp\t192.168.0.50:37199\n")
        m = parse_mdns(out)
        self.assertEqual(m[0], {"name": "adb-X-abc", "kind": "connect", "host": "192.168.0.50", "port": 41235})
        self.assertEqual(m[1]["kind"], "pairing")


if __name__ == "__main__":
    unittest.main()
