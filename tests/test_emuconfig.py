import json
import unittest

from thoranalyzer import emuconfig, parsers

# Values read from the user's real Thor on 2026-10-15.
REAL_RA = """###FILE|com.retroarch|cfg|/sdcard/Android/data/com.retroarch/files/retroarch.cfg
cheevos_enable = "true"
cheevos_hardcore_mode_enable = "true"
cheevos_password = "SECRET"
cheevos_token = "TOKEN123"
input_enable_hotkey_btn = "nul"
input_exit_emulator_btn = "nul"
input_hold_fast_forward_btn = "nul"
input_load_state_btn = "nul"
input_menu_toggle_btn = "nul"
input_menu_toggle_gamepad_combo = "0"
input_quit_gamepad_combo = "0"
input_save_state_btn = "nul"
savestate_auto_load = "false"
savestate_auto_save = "false"
system_directory = "/storage/emulated/0/RetroArch/system"
video_driver = "gl"
"""
REAL_DOLPHIN = """###FILE|org.dolphinemu.dolphinemu|main|/sdcard/Android/data/org.dolphinemu.dolphinemu/files/Config/Dolphin.ini
[Analytics]
[Core]
GFXBackend = Vulkan
###FILE|org.dolphinemu.dolphinemu|gfx|/sdcard/Android/data/org.dolphinemu.dolphinemu/files/Config/GFX.ini
[Settings]
InternalResolution = 3
ShaderCompilationMode = 2
"""
REAL_ARMSX2 = "###FILE|com.armsx2|json|/sdcard/Android/data/com.armsx2/files/armsx2-settings.json\n" + json.dumps(
    {"global": {"renderer": "auto", "upscaleFloat": 1, "customDriverId": "", "enableFastBoot": True, "raToken": "SECRET"}})


def snap(raw_emu, apps, roots=("/sdcard/roms",)):
    s = parsers.parse_all({"emu_configs": raw_emu})
    s["apps"] = [{"package": p, "version_name": "1"} for p in apps]
    s["library"]["roots"] = [{"path": r, "files": 1, "bytes": 1} for r in roots]
    return s


def by_id(entries):
    return {f["id"]: f for e in entries for f in e["findings"]}


class ScriptTest(unittest.TestCase):
    def test_only_whitelisted_keys_leave_the_device(self):
        script = emuconfig.scan_script()
        self.assertIn("grep -E '^(video_driver|", script)
        self.assertNotIn("password", script)
        self.assertNotIn("token", script.lower())

    def test_parser_drops_unlisted_keys_even_if_sent(self):
        cfg = emuconfig.parse(REAL_RA + REAL_ARMSX2)
        self.assertNotIn("cheevos_password", cfg["com.retroarch"]["cfg"]["values"])
        self.assertNotIn("cheevos_token", cfg["com.retroarch"]["cfg"]["values"])
        self.assertNotIn("raToken", cfg["com.armsx2"]["json"]["values"])

    def test_first_readable_path_wins(self):
        raw = ("###FILE|com.retroarch|cfg|/a/retroarch.cfg\nvideo_driver = \"vulkan\"\n"
               "###FILE|com.retroarch|cfg|/b/retroarch.cfg\nvideo_driver = \"gl\"\n")
        self.assertEqual(emuconfig.parse(raw)["com.retroarch"]["cfg"]["values"]["video_driver"], "vulkan")


class RealThorChecksTest(unittest.TestCase):
    def setUp(self):
        self.s = snap(REAL_RA + REAL_DOLPHIN + REAL_ARMSX2,
                      ["com.retroarch", "org.dolphinemu.dolphinemu", "com.armsx2", "me.magnum.melonds.nightly"])
        self.entries = emuconfig.audit(self.s)
        self.f = by_id(self.entries)

    def test_retroarch(self):
        f = self.f
        self.assertEqual(f["emu_retroarch_video"]["status"], "warn")
        self.assertEqual(f["emu_retroarch_hotkeys"]["status"], "warn")
        self.assertEqual(f["emu_retroarch_hotkeys"]["severity"], "medium")  # no hotkey enable/quit
        self.assertTrue(f["emu_retroarch_hotkeys"]["current"].startswith("0/6 bound"))
        self.assertEqual(f["emu_retroarch_autostate"]["status"], "info")    # hardcore on -> states disabled
        self.assertEqual(f["emu_retroarch_bios"]["status"], "warn")
        self.assertEqual(f["emu_retroarch_bios"]["recommended"], "/sdcard/roms/bios")

    def test_dolphin(self):
        f = self.f
        self.assertEqual(f["emu_dolphin_backend"]["status"], "pass")
        self.assertEqual(f["emu_dolphin_resolution"]["status"], "pass")
        self.assertEqual(f["emu_dolphin_shaders"]["status"], "pass")
        self.assertEqual(f["emu_dolphin_discchange"]["status"], "warn")
        self.assertEqual(f["emu_dolphin_region"]["current"], "default")

    def test_armsx2(self):
        f = self.f
        self.assertEqual(f["emu_armsx2_upscale"]["status"], "warn")
        self.assertEqual(f["emu_armsx2_renderer"]["status"], "pass")
        self.assertEqual(f["emu_armsx2_driver"]["status"], "info")

    def test_entries(self):
        st = {e["package"]: e["status"] for e in self.entries}
        self.assertEqual(st["me.magnum.melonds.nightly"], "not_audited")
        self.assertEqual(st["com.retroarch"], "audited")
        self.assertNotIn("com.retroarch.aarch64", st)  # not installed

    def test_bios_dir_normalised(self):
        s = snap(REAL_RA.replace("/storage/emulated/0/RetroArch/system", "/storage/emulated/0/roms/bios/"), ["com.retroarch"])
        self.assertEqual(by_id(emuconfig.audit(s))["emu_retroarch_bios"]["status"], "pass")

    def test_fully_configured_retroarch(self):
        good = (REAL_RA.replace('video_driver = "gl"', 'video_driver = "vulkan"')
                .replace('cheevos_hardcore_mode_enable = "true"', 'cheevos_hardcore_mode_enable = "false"')
                .replace('savestate_auto_save = "false"', 'savestate_auto_save = "true"')
                .replace('savestate_auto_load = "false"', 'savestate_auto_load = "true"')
                .replace('"nul"', '"109"'))
        f = by_id(emuconfig.audit(snap(good, ["com.retroarch"])))
        for k in ("video", "hotkeys", "autostate"):
            self.assertEqual(f[f"emu_retroarch_{k}"]["status"], "pass", k)

    def test_dolphin_shader_modes(self):
        # Values follow Dolphin's ShaderCompilationMode enum: 1 is *Exclusive* ubershaders, not a pass.
        expect = {"0": "warn", "1": "info", "2": "pass", "3": "info"}
        for mode, status in expect.items():
            raw = REAL_DOLPHIN.replace("ShaderCompilationMode = 2", f"ShaderCompilationMode = {mode}")
            f = by_id(emuconfig.audit(snap(raw, ["org.dolphinemu.dolphinemu"])))["emu_dolphin_shaders"]
            self.assertEqual(f["status"], status, mode)
        self.assertIn("Exclusive", by_id(emuconfig.audit(snap(REAL_DOLPHIN.replace("= 2", "= 1"), ["org.dolphinemu.dolphinemu"])))
                      ["emu_dolphin_shaders"]["current"])

    def test_retroarch_sram_autosave(self):
        self.assertNotIn("emu_retroarch_sram", self.f)  # key absent -> RetroArch's 10 s Android default applies
        f = by_id(emuconfig.audit(snap(REAL_RA + 'autosave_interval = "0"\n', ["com.retroarch"])))
        self.assertEqual(f["emu_retroarch_sram"]["status"], "warn")
        f = by_id(emuconfig.audit(snap(REAL_RA + 'autosave_interval = "10"\n', ["com.retroarch"])))
        self.assertEqual(f["emu_retroarch_sram"]["status"], "pass")
        self.assertIn("autosave_interval", emuconfig.scan_script())

    def test_installed_without_config(self):
        e = emuconfig.audit(snap("", ["org.dolphinemu.dolphinemu"]))
        self.assertEqual(e[0]["status"], "no_config")
        self.assertEqual(e[0]["findings"], [])

    def test_ayn_hw(self):
        hw = parsers.parse_ayn_hw("fan_speed=4500\nfan_duty=10000\nfan_period=50000\nfan_state=1\ngpu_min_mhz=401\ngpu_max_mhz=680\nperf_prop=0")
        self.assertEqual((hw["fan_rpm"], hw["fan_duty_pct"], hw["fan_on"], hw["gpu_min_mhz"]), (4500, 20, True, 401))
        self.assertIsNone(parsers.parse_ayn_hw("")["fan_rpm"])
        self.assertEqual(parsers.parse_ayn_hw("charge_limit_kernel=1")["charge_limit_kernel"], 1)


if __name__ == "__main__":
    unittest.main()
