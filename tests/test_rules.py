import copy
import unittest
from pathlib import Path

from thoranalyzer import parsers, report, rules
from thoranalyzer.collector import split_sections

FIXTURE = Path(__file__).resolve().parent.parent / "fixtures" / "demo_thor.txt"


def demo_snapshot():
    return parsers.parse_all(split_sections(FIXTURE.read_text()))


def by_id(analysis):
    return {f["id"]: f for f in analysis["findings"]}


class RulesOnDemoTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.snap = demo_snapshot()
        cls.a = rules.analyse(cls.snap)
        cls.f = by_id(cls.a)

    def test_score_shape(self):
        sc = self.a["score"]
        self.assertTrue(0 <= sc["value"] <= 100)
        self.assertIn(sc["grade"], {"Excellent", "Good", "Needs attention", "Poor"})
        self.assertEqual(sum(sc["counts"].values()), len(self.a["findings"]))

    def test_expected_findings(self):
        f = self.f
        self.assertEqual(f["device_identity"]["status"], "pass")
        self.assertEqual(f["firmware_version"]["status"], "warn")
        self.assertEqual(f["animations"]["status"], "warn")
        self.assertEqual(f["animations"]["fix"], "animations_half")
        self.assertEqual(f["screen_timeout"]["status"], "warn")
        self.assertEqual(f["fan_mode"]["status"], "pass")
        self.assertFalse(f["fan_mode"]["inferred"])  # confirmed on a real Thor (B-01)
        self.assertIn("RPM", f["fan_mode"]["current"])
        self.assertEqual(f["obtainium"]["status"], "pass")
        self.assertEqual(f["outdated_org.yuzu.yuzu_emu"]["status"], "warn")
        self.assertEqual(f["outdated_io.github.lime3ds.android"]["status"], "warn")
        self.assertEqual(f["cov_wiiu"]["status"], "fail")  # Wii U games, no Cemu
        self.assertEqual(f["n3ds_format"]["status"], "info")  # Azahar 2124.3+ opens .3ds again
        self.assertEqual(f["minver_org.azahar_emu.azahar"]["status"], "warn")  # 2124.3 < 2126.2 security fix
        self.assertEqual(f["minver_org.azahar_emu.azahar"]["severity"], "high")
        self.assertEqual(f["fan_reference"]["current"], "CPU temperature")
        self.assertFalse(f["fan_reference"]["inferred"])  # verified on a real Thor (B-27)
        self.assertIn("dual-screen emulators", f["refresh_rate"]["why"])
        self.assertEqual(f["frontend_home"]["status"], "info")
        self.assertEqual(f["battery_health"]["status"], "pass")
        self.assertEqual(f["refresh_rate"]["current"], "Capped at 120 Hz (panels support up to 120 Hz)")
        self.assertIn("QCS8550", f["variant"]["current"])

    def test_sorted_by_status(self):
        order = [f["status"] for f in self.a["findings"]]
        self.assertEqual(order[0], "fail")
        self.assertEqual(order[-1], "pass")

    def test_coverage(self):
        cov = {r["system"]: r for r in self.a["coverage"]}
        self.assertEqual(cov["n3ds"]["state"], "optimal")   # Azahar installed
        self.assertEqual(cov["switch"]["state"], "outdated")  # only yuzu
        self.assertEqual(cov["wiiu"]["state"], "missing")
        self.assertEqual(cov["wiiu"]["games"], 1)

    def test_sources_resolve(self):
        for f in self.a["findings"]:
            if f["source"]:
                self.assertIn(f["source"], self.a["sources"], f["id"])

    def test_vendor_settings(self):
        rows = {r["key"]: r for r in self.a["vendor_settings"]}
        self.assertEqual(rows["fan_mode"]["decoded"], "Smart")
        self.assertTrue(rows["fan_mode"]["known"])

    def test_markdown(self):
        md = report.to_markdown(self.snap, self.a)
        self.assertIn("Optimisation score", md)
        self.assertIn("AYN Thor (Pro)", md)
        self.assertNotIn("DEMO0000THOR", md)  # serial redacted by default


class RulesVariationsTest(unittest.TestCase):
    def setUp(self):
        self.snap = copy.deepcopy(demo_snapshot())

    def test_animations_fixed(self):
        for k in ("window_animation_scale", "transition_animation_scale", "animator_duration_scale"):
            self.snap["settings"]["global"][k] = "0.5"
        self.assertEqual(by_id(rules.analyse(self.snap))["animations"]["status"], "pass")

    def test_missing_animation_keys_default_to_1x(self):
        for k in ("window_animation_scale", "transition_animation_scale", "animator_duration_scale"):
            self.snap["settings"]["global"].pop(k)
        self.assertEqual(by_id(rules.analyse(self.snap))["animations"]["status"], "warn")

    def test_newer_firmware_passes(self):
        self.snap["identity"]["firmware_version"] = "1.0.1.2"
        self.assertEqual(by_id(rules.analyse(self.snap))["firmware_version"]["status"], "pass")

    def test_unknown_firmware(self):
        self.snap["identity"]["firmware_version"] = None
        self.assertEqual(by_id(rules.analyse(self.snap))["firmware_version"]["status"], "unknown")

    def test_no_library(self):
        self.snap["library"] = {"roots": [], "systems": {}, "bios_files": []}
        f = by_id(rules.analyse(self.snap))
        self.assertEqual(f["rom_folder"]["status"], "info")
        self.assertNotIn("cov_wiiu", f)  # no games -> optional system, no finding

    def test_no_obtainium_hurts_score(self):
        base = rules.analyse(self.snap)["score"]["value"]
        self.snap["apps"] = [a for a in self.snap["apps"] if a["package"] != "dev.imranr.obtainium"]
        a = rules.analyse(self.snap)
        self.assertEqual(by_id(a)["obtainium"]["status"], "warn")
        self.assertLess(a["score"]["value"], base)

    def test_fan_off_warns(self):
        self.snap["settings"]["system"]["fan_mode"] = "0"
        self.assertEqual(by_id(rules.analyse(self.snap))["fan_mode"]["status"], "warn")

    def set_version(self, pkg, version):
        next(a for a in self.snap["apps"] if a["package"] == pkg)["version_name"] = version

    def test_old_azahar_cannot_open_3ds(self):
        self.set_version("org.azahar_emu.azahar", "2122.1")
        f = by_id(rules.analyse(self.snap))["n3ds_format"]
        self.assertEqual(f["status"], "warn")
        self.assertIn("2124.3", f["recommended"])

    def test_patched_azahar_has_no_security_warning(self):
        self.set_version("org.azahar_emu.azahar", "2126.2")
        self.assertNotIn("minver_org.azahar_emu.azahar", by_id(rules.analyse(self.snap)))

    def test_refresh_rate_without_dual_screen_emulators(self):
        self.snap["apps"] = [a for a in self.snap["apps"]
                             if not set(rules.APPS.get(a["package"], {}).get("systems", [])) & {"nds", "n3ds", "wiiu"}]
        self.assertNotIn("dual-screen emulators", by_id(rules.analyse(self.snap))["refresh_rate"]["why"])

    def test_ps2_recommends_armsx2(self):
        cov = {r["system"]: r for r in rules.analyse(self.snap)["coverage"]}
        self.assertEqual([a["name"] for a in cov["ps2"]["recommended"]], ["ARMSX2"])
        self.assertEqual(cov["ps2"]["state"], "ok")  # demo has only NetherSX2
        self.assertEqual([a["name"] for a in cov["psx"]["recommended"]], ["RetroArch (AArch64)"])

    def add_app(self, pkg, version="1.0"):
        self.snap["apps"].append({**self.snap["apps"][0], "package": pkg, "version_name": version})

    def test_pc_recommends_gamenative(self):
        self.add_app("com.winlator.cmod", "cmod_v13.1")
        a = rules.analyse(self.snap)
        pc = {r["system"]: r for r in a["coverage"]}["pc"]
        self.assertEqual([x["name"] for x in pc["recommended"]], ["GameNative"])
        self.assertEqual(pc["state"], "outdated")
        self.assertEqual(by_id(a)["outdated_com.winlator.cmod"]["recommended"], "Winlator-Ludashi")
        self.add_app("app.gamenative", "1.3.0")
        pc = {r["system"]: r for r in rules.analyse(self.snap)["coverage"]}["pc"]
        self.assertEqual(pc["state"], "optimal")

    def test_gamenative_setup_card(self):
        self.assertNotIn("gamenative_setup", by_id(rules.analyse(self.snap)))
        base = rules.analyse(self.snap)["score"]["value"]
        self.add_app("app.gamenative", "1.3.0")
        a = rules.analyse(self.snap)
        f = by_id(a)["gamenative_setup"]
        self.assertEqual(f["status"], "info")
        self.assertTrue(any("FEXCore" in step for step in f["how"]))
        self.assertGreaterEqual(a["score"]["value"], base)  # a guide, not a penalty
        emu = {e["package"]: e for e in a["emulator_audit"]}
        self.assertEqual(emu["app.gamenative"]["status"], "not_audited")

    def test_hot_battery(self):
        self.snap["battery"]["temperature_c"] = 47.0
        self.assertEqual(by_id(rules.analyse(self.snap))["battery_temp"]["status"], "fail")

    def test_full_storage(self):
        d = self.snap["storage"]["data"]
        d["avail_kb"] = d["total_kb"] * 0.03
        self.assertEqual(by_id(rules.analyse(self.snap))["storage_free"]["status"], "fail")

    def test_not_a_thor(self):
        self.snap["identity"].update(model="Pixel 8", device="shiba", product="shiba", vendor_name="", manufacturer="Google")
        self.assertEqual(by_id(rules.analyse(self.snap))["device_identity"]["status"], "warn")

    def test_empty_snapshot_does_not_crash(self):
        a = rules.analyse(parsers.parse_all({}))
        self.assertIsInstance(a["findings"], list)


if __name__ == "__main__":
    unittest.main()
