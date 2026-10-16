import unittest

from thoranalyzer import parsers, rules, storage

# Shaped like the real Thor's `storage` section on 2026-10-16 (du -sk output is tab-separated).
SECTION = """#TOP
1319036\t/sdcard/Download
610897\t/sdcard/roms
335546\t/sdcard/Android
12979\t/sdcard/RetroArch
4\t/sdcard/DCIM
#DATA
57987\t/sdcard/Android/data/com.armsx2
53645\t/sdcard/Android/data/org.dolphinemu.dolphinemu
40960\t/sdcard/Android/data/org.yuzu.yuzu_emu
119\t/sdcard/Android/data/com.retroarch
#MEDIA
207992\t/sdcard/Android/media/com.iisulauncher
#OBB
4\t/sdcard/Android/obb/com.retroarch
#CACHE
22927\t/sdcard/Android/data/org.dolphinemu.dolphinemu/cache
3087\t/sdcard/Android/data/com.xiaoji.egggame/cache
10766\t/sdcard/RetroArch/downloads/core_backups
1103\t/sdcard/Android/data/com.armsx2/files/cache
#DOWNLOAD
566180077|1756030740|/sdcard/Download/gamenative-v1.1.1.apk
182657615|1760563000|/sdcard/Download/Dragon Quest IX (Europe).zip
142864841|1753616000|/sdcard/Download/Rhythm Paradise (Europe).zip
78201|1760556840|/sdcard/Download/obtainium-emulation-pack-v8.0.1.json
#PACKAGES
package:com.armsx2
package:org.dolphinemu.dolphinemu
package:com.retroarch
package:com.iisulauncher
package:com.xiaoji.egggame
"""
ROMS = """ROOT|/sdcard/roms
F|268435456|/sdcard/roms/nds/Dragon Quest IX (Europe).nds
F|268435456|/sdcard/roms/nds/Other (Europe).nds
F|4194304|/sdcard/roms/Ps2/Bios/x/SCPH-70004.BIN
F|900000000|/sdcard/roms/gc/Game.iso
"""


def snap(section=SECTION):
    s = parsers.parse_all({"storage": section, "roms": ROMS})
    s["apps"] = []
    return s


class StorageTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.s = snap()
        cls.rep = storage.report(cls.s)
        cls.f = {f["id"]: f for f in storage.check(cls.s)}

    def test_parse(self):
        u = self.s["storage_usage"]
        self.assertEqual(u["top"][0], {"path": "/sdcard/Download", "bytes": 1319036 * 1024})
        self.assertEqual(len(u["downloads"]), 4)
        self.assertIn("com.armsx2", u["packages"])

    def test_leftovers(self):
        self.assertEqual([r["package"] for r in self.rep["leftovers"]], ["org.yuzu.yuzu_emu"])
        self.assertIn("org.yuzu.yuzu_emu (40 MB)", self.f["storage_leftovers"]["details"])

    def test_downloads(self):
        kinds = {d["name"]: d["kind"] for d in self.rep["downloads"]}
        self.assertEqual(kinds["gamenative-v1.1.1.apk"], "installer")
        self.assertEqual(kinds["Dragon Quest IX (Europe).zip"], "extracted")  # the .nds is in the library
        self.assertEqual(kinds["Rhythm Paradise (Europe).zip"], "archive")
        self.assertIn("1 archive already in your library", self.f["storage_downloads"]["current"])

    def test_caches(self):
        labels = [c["label"] for c in self.rep["caches"]]
        self.assertEqual(labels[0], "Dolphin cache")
        self.assertIn("RetroArch core backups (kept after each core update)", labels)
        apps = {r["package"]: r for r in self.rep["apps"]}
        self.assertEqual(apps["org.dolphinemu.dolphinemu"]["cache"], 22927 * 1024)
        self.assertEqual(apps["com.iisulauncher"]["media"], 207992 * 1024)
        self.assertNotIn("storage_caches", self.f)  # 37 MB < 50 MB threshold

    def test_compression_ignores_bios(self):
        comp = {c["system"]: c for c in self.rep["compress"]}
        self.assertEqual(set(comp), {"nds", "gc"})
        self.assertEqual(comp["gc"]["target"], ".rvz")
        self.assertEqual(self.f["storage_compress"]["status"], "info")

    def test_storage_findings_dont_change_the_score(self):
        self.assertTrue(all(f["status"] == "info" for f in self.f.values()))

    def test_old_snapshot_without_section(self):
        s = snap("")
        self.assertEqual(storage.report(s), {"available": False})
        self.assertEqual(storage.check(s), [])
        self.assertFalse(rules.analyse(s)["storage"]["available"])

    def test_scan_section_lists_extra_caches(self):
        self.assertIn('"/sdcard/RetroArch/downloads/core_backups"', storage.scan_section())
