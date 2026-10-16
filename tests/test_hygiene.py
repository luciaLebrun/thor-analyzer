import unittest

from thoranalyzer import hygiene, parsers, rules

# Shaped like the user's real library on 2026-10-16, plus a few other classic mistakes.
ROMS = """ROOT|/sdcard/roms
F|67108864|/sdcard/roms/nds/Picross 3D (Europe).nds
F|1048576|/sdcard/roms/nds/Picross 3D (Europe).sav
F|33554432|/sdcard/roms/nds/4689 - Mario Party DS (Europe) (Rev 1).nds
F|8192|/sdcard/roms/nds/4689 - Mario Party DS (Europe) (Rev 1).sav
F|8192|/sdcard/roms/nds/Mario Party DS (Europe) (Rev 1).sav
F|19278915|/sdcard/roms/nds/Mario Party DS (Europe) (Rev 1).ml0
F|8192|/sdcard/roms/nds/Old Game (Europe).sav
F|28170497|/sdcard/roms/Ps2/Bios/ps2-bios-europe.zip
F|4194304|/sdcard/roms/Ps2/Bios/ps2 bios europe/SCPH-70004_BIOS_V12_EUR_200_(PAL)/SCPH-70004_BIOS_V12_EUR_200.BIN
F|187|/sdcard/roms/Ps2/Bios/__MACOSX/ps2 bios europe/._SCPH-70004_BIOS_V12_EUR_200.BIN
F|120|/sdcard/roms/Ps2/Bios/ps2 bios europe/.DS_Store
F|900000000|/sdcard/roms/ps2/Shadow of the Colossus.zip
F|700000000|/sdcard/roms/psx/Final Fantasy VII (Disc 1).bin
F|100|/sdcard/roms/psx/Final Fantasy VII (Disc 1).cue
F|700000000|/sdcard/roms/psx/Final Fantasy VII (Disc 2).bin
F|100|/sdcard/roms/psx/Final Fantasy VII (Disc 2).cue
F|500000000|/sdcard/roms/psx/Crash Bandicoot.bin
F|300000000|/sdcard/roms/psx/Spyro (Track 1).bin
F|10000000|/sdcard/roms/psx/Spyro (Track 2).bin
F|100|/sdcard/roms/psx/Spyro.cue
F|400000000|/sdcard/roms/psx/Tekken 3.chd
F|600000000|/sdcard/roms/psx/Tekken 3.bin
F|100|/sdcard/roms/psx/Tekken 3.cue
F|6|/sdcard/roms/Steam/Stardew Valley.steam
F|1000|/sdcard/roms/My Stuff/readme.bin
F|4096|/sdcard/roms/stray.gba
F|1048576|/sdcard/roms/snes/Picross NP Vol. 1 (Japan) (NP).sfc
"""


def snap(roms=ROMS):
    s = parsers.parse_all({"roms": roms})
    s["apps"] = []
    return s


def by_id(findings):
    return {f["id"]: f for f in findings}


class ParserTest(unittest.TestCase):
    def test_nested_bios_and_junk_are_not_games(self):
        lib = snap()["library"]
        ps2 = lib["systems"]["ps2"]   # "Ps2/Bios/…" and "ps2/…" are the same folder on Android
        self.assertEqual((ps2["games"], ps2["files"]), (1, 1))  # BIOS dumps and junk aren't counted
        self.assertNotIn("bin", ps2["exts"])
        self.assertEqual(lib["systems"]["nds"]["games"], 2)  # saves and .ml0 states aren't games
        self.assertEqual(len(lib["files"]), ROMS.count("\nF|"))

    def test_no_chd_finding_for_bios_bins(self):
        roms = "\n".join(l for l in ROMS.splitlines() if "/psx/" not in l)
        ids = by_id(rules.analyse(snap(roms))["findings"])
        self.assertNotIn("chd", ids)


class HygieneTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.f = by_id(hygiene.check(snap()))

    def test_orphan_saves(self):
        f = self.f["hyg_orphan_saves"]
        self.assertEqual(f["status"], "warn")  # the .ml0 state points at a renamed game with no state yet
        text = "\n".join(f["details"])
        self.assertIn("already has its own .sav", text)     # Mario Party: old save, game has its own
        self.assertIn("which has no .ml0 yet", text)
        self.assertIn("Old Game (Europe).sav → no matching game", text)
        self.assertNotIn("Picross", text)

    def test_bios_location_grouped(self):
        f = self.f["hyg_bios_location"]
        self.assertEqual(f["status"], "warn")
        self.assertIn("Ps2/Bios/ (2 files)", f["details"])
        self.assertIn("unzip", f["why"])

    def test_junk(self):
        f = self.f["hyg_junk"]
        self.assertEqual(f["current"].split()[0], "2")
        self.assertIn("Ps2/Bios/__MACOSX/ (1 file)", f["details"])

    def test_formats(self):
        f = self.f["hyg_formats"]
        self.assertIn("ps2/Shadow of the Colossus.zip (.zip)", f["details"])
        self.assertNotIn("Steam", f["current"])      # .steam is valid for ES-DE's steam system

    def test_unknown_folder(self):
        self.assertEqual(self.f["hyg_folders"]["details"], ["My Stuff"])

    def test_bin_without_cue(self):
        f = self.f["hyg_bin_cue"]
        self.assertEqual(f["details"], ["psx/Crash Bandicoot.bin"])  # Spyro tracks and FF7 discs have their .cue

    def test_multidisc(self):
        self.assertEqual(self.f["hyg_m3u"]["details"], ["psx/Final Fantasy VII (2 discs)"])
        roms = ROMS + "F|100|/sdcard/roms/psx/Final Fantasy VII.m3u\n"
        self.assertNotIn("hyg_m3u", by_id(hygiene.check(snap(roms))))

    def test_duplicates(self):
        f = self.f["hyg_duplicates"]
        self.assertEqual(len(f["details"]), 1)
        self.assertIn("Tekken 3.chd", f["details"][0])
        self.assertIn("Tekken 3.bin", f["details"][0])

    def test_loose(self):
        self.assertEqual(self.f["hyg_loose"]["details"], ["/sdcard/roms/stray.gba"])

    def test_clean_library_has_no_findings(self):
        clean = ("ROOT|/sdcard/roms\nF|1048576|/sdcard/roms/snes/Game.sfc\nF|2048|/sdcard/roms/snes/Game.srm\n"
                 "F|500|/sdcard/roms/bios/scph5501.bin\n")
        self.assertEqual(hygiene.check(snap(clean)), [])

    def test_sources_resolve(self):
        a = rules.analyse(snap())
        for f in a["findings"]:
            if f["source"]:
                self.assertIn(f["source"], a["sources"], f["id"])
