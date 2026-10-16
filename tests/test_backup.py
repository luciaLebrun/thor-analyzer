"""Backup/restore end to end: real Adb wrapper + fake adb running the device scripts on a temp "console"."""

import gzip
import json
import os
import stat
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from thoranalyzer import backup
from thoranalyzer.adb import Adb, AdbError

FAKE_ADB = Path(__file__).resolve().parent / "fake_adb.py"
SERIAL = "FAKE123"

DEVICE_FILES = {
    "sdcard/RetroArch/saves/Snes9x/Picross NP Vol. 1 (Japan) (NP).srm": b"snes-save",
    "sdcard/RetroArch/states/Snes9x/Picross.state": b"state",
    "sdcard/Android/data/com.armsx2/files/memcards/mcd001.ps2": b"memcard-1",
    "sdcard/Android/data/org.dolphinemu.dolphinemu/files/GC/USA/Card A/save.gci": b"gc-save",
    "sdcard/roms/nds/Picross 3D (Europe).nds": b"rom",
    "sdcard/roms/nds/Picross 3D (Europe).sav": b"ds-save",
    "sdcard/roms/nds/It's Mario.sav": b"quote-save",
}


def snapshot(apps=("com.retroarch", "com.armsx2", "org.dolphinemu.dolphinemu"), serialno="cbe8079b"):
    return {
        "identity": {"model": "AYN Thor", "serialno": serialno, "firmware_version": "1.0.0.377"},
        "apps": [{"package": p, "version_name": "1.0"} for p in apps],
        "library": {"roots": [{"path": "/sdcard/roms"}], "files": [
            {"root": 0, "rel": "nds/Picross 3D (Europe).nds", "size": 3},
            {"root": 0, "rel": "nds/Picross 3D (Europe).sav", "size": 7},
            {"root": 0, "rel": "nds/It's Mario.sav", "size": 10},
            {"root": 0, "rel": "nds/._junk.sav", "size": 1}]},
        "emu_configs": {"com.retroarch": {"cfg": {"values": {"savefile_directory": "/storage/emulated/0/RetroArch/saves"}}}},
    }


class BackupTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        FAKE_ADB.chmod(FAKE_ADB.stat().st_mode | stat.S_IXUSR)
        cls.adb = Adb(str(FAKE_ADB))

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "device"
        self.dest = Path(self.tmp.name) / "backups"
        for rel, data in DEVICE_FILES.items():
            (self.root / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.root / rel).write_bytes(data)
        (self.root / "data/local/tmp").mkdir(parents=True)
        self.env = mock.patch.dict(os.environ, {"FAKE_ROOT": str(self.root), "FAKE_RUNNING": ""})
        self.env.start()

    def tearDown(self):
        self.env.stop()
        self.tmp.cleanup()

    def test_plan(self):
        p = backup.plan(self.adb, SERIAL, snapshot())
        ids = {s["id"]: s for s in p["sources"]}
        self.assertEqual(set(ids), {"retroarch", "armsx2", "dolphin", "rom_saves"})
        self.assertEqual([x["path"] for x in ids["rom_saves"]["paths"]],
                         ["sdcard/roms/nds/Picross 3D (Europe).sav", "sdcard/roms/nds/It's Mario.sav"])  # no ._ junk
        self.assertEqual(ids["retroarch"]["paths"][0]["path"], "sdcard/RetroArch/saves")  # custom dir == default: once
        self.assertEqual(p["running"], [])
        self.assertFalse(list((self.root / "data/local/tmp").iterdir()))  # script cleaned up

    def test_backup_and_list(self):
        r = backup.run(self.adb, SERIAL, snapshot(), self.dest)
        self.assertEqual(r["files"], 6)
        archive = self.dest / r["file"]
        self.assertTrue(archive.name.endswith(".tar.gz"))
        self.assertEqual(archive.parent.name, "AYN-Thor-cbe8079b")
        with tarfile.open(archive, "r:gz") as tf:
            names = sorted(m.name for m in tf.getmembers() if m.isfile())
            self.assertIn("sdcard/roms/nds/It's Mario.sav", names)
            self.assertNotIn("sdcard/roms/nds/Picross 3D (Europe).nds", names)   # games aren't saves
        listed = backup.list_backups(self.dest)
        self.assertEqual(len(listed), 1)
        self.assertEqual(listed[0]["file"], r["file"])
        self.assertEqual(listed[0]["device"]["serialno"], "cbe8079b")
        self.assertFalse(list((self.root / "data/local/tmp").iterdir()))

    def test_nothing_to_back_up(self):
        empty = Path(self.tmp.name) / "empty"
        (empty / "data/local/tmp").mkdir(parents=True)
        with mock.patch.dict(os.environ, {"FAKE_ROOT": str(empty)}):
            with self.assertRaises(AdbError):
                backup.run(self.adb, SERIAL, snapshot(), self.dest)

    def test_restore_in_place_with_safety_copy(self):
        r = backup.run(self.adb, SERIAL, snapshot(), self.dest)
        srm = self.root / "sdcard/RetroArch/saves/Snes9x/Picross NP Vol. 1 (Japan) (NP).srm"
        mc = self.root / "sdcard/Android/data/com.armsx2/files/memcards/mcd001.ps2"
        inode = srm.stat().st_ino
        srm.write_bytes(b"newer progress")
        mc.write_bytes(b"newer memcard")
        res = backup.restore(self.adb, SERIAL, snapshot(), r["file"], ["retroarch"], self.dest)
        self.assertEqual(res["failed"], [])
        self.assertEqual(srm.read_bytes(), b"snes-save")
        self.assertEqual(srm.stat().st_ino, inode)            # written in place: owner and inode kept
        self.assertEqual(mc.read_bytes(), b"newer memcard")   # not selected: untouched
        safety = self.dest / res["safety_backup"]
        self.assertIn("before-restore", safety.name)
        with tarfile.open(safety, "r:gz") as tf:
            self.assertEqual(tf.extractfile("sdcard/RetroArch/saves/Snes9x/Picross NP Vol. 1 (Japan) (NP).srm").read(),
                             b"newer progress")
        self.assertFalse(list((self.root / "data/local/tmp").iterdir()))

    def test_restore_recreates_deleted_save(self):
        r = backup.run(self.adb, SERIAL, snapshot(), self.dest)
        sav = self.root / "sdcard/roms/nds/It's Mario.sav"
        sav.unlink()
        backup.restore(self.adb, SERIAL, snapshot(), r["file"], ["rom_saves"], self.dest)
        self.assertEqual(sav.read_bytes(), b"quote-save")

    def test_restore_refused_while_emulator_runs(self):
        r = backup.run(self.adb, SERIAL, snapshot(), self.dest)
        with mock.patch.dict(os.environ, {"FAKE_RUNNING": "com.armsx2"}):
            with self.assertRaisesRegex(AdbError, "Close ARMSX2 first"):
                backup.restore(self.adb, SERIAL, snapshot(), r["file"], ["armsx2"], self.dest)
        self.assertEqual(len(backup.list_backups(self.dest)), 1)  # refused before any safety backup

    def test_restore_skips_apps_that_are_not_installed(self):
        r = backup.run(self.adb, SERIAL, snapshot(), self.dest)
        with self.assertRaisesRegex(AdbError, "com.armsx2 not installed"):
            backup.restore(self.adb, SERIAL, snapshot(apps=("com.retroarch",)), r["file"], ["armsx2"], self.dest)

    def test_restore_refuses_other_console_and_bad_paths(self):
        r = backup.run(self.adb, SERIAL, snapshot(), self.dest)
        with self.assertRaisesRegex(AdbError, "another console"):
            backup.restore(self.adb, SERIAL, snapshot(serialno="other"), r["file"], ["retroarch"], self.dest)
        for bad in ("../../etc/passwd.tar.gz", "/etc/hosts", ""):
            with self.assertRaises(AdbError):
                backup.restore(self.adb, SERIAL, snapshot(), bad, ["retroarch"], self.dest)

    def test_malicious_archive_members_are_ignored(self):
        r = backup.run(self.adb, SERIAL, snapshot(), self.dest)
        archive = self.dest / r["file"]
        evil = Path(self.tmp.name) / "evil.txt"
        evil.write_bytes(b"x")
        with tempfile.TemporaryDirectory() as t:
            raw = Path(t) / "a.tar"
            with gzip.open(archive) as g:
                raw.write_bytes(g.read())
            with tarfile.open(raw, "a") as tf:
                tf.add(evil, arcname="sdcard/RetroArch/saves/../../../escape.txt")
            with open(raw, "rb") as src, gzip.open(archive, "wb") as dst:
                dst.write(src.read())
        backup.restore(self.adb, SERIAL, snapshot(), r["file"], ["retroarch"], self.dest)
        self.assertFalse((self.root / "escape.txt").exists())
        self.assertFalse((self.root.parent / "escape.txt").exists())

    def test_safe_member_and_paths(self):
        self.assertTrue(backup.safe_member("sdcard/RetroArch/saves/a.srm"))
        self.assertTrue(backup.safe_member("storage/1A2B-3C4D/roms/nds/a.sav"))
        for bad in ("/sdcard/a", "sdcard/../x", "etc/passwd", "data/local/tmp/x"):
            self.assertFalse(backup.safe_member(bad), bad)
        self.assertEqual(backup._device_path("/storage/emulated/0/RetroArch/saves/"), "sdcard/RetroArch/saves")
        self.assertEqual(backup._device_path("/storage/1A2B-3C4D/roms"), "storage/1A2B-3C4D/roms")


class ConfigTest(unittest.TestCase):
    def test_set_backup_dir(self):
        with tempfile.TemporaryDirectory() as t, mock.patch.object(backup, "CONFIG", Path(t) / "config.json"):
            self.assertEqual(backup.backup_dir(), backup.DEFAULT_DIR)
            path = backup.set_backup_dir(str(Path(t) / "nas share" / "thor"))
            self.assertTrue(path.is_dir())
            self.assertEqual(backup.backup_dir(), path)
            self.assertEqual(json.loads((Path(t) / "config.json").read_text())["backup_dir"], str(path))
            for bad in ("", "relative/path"):
                with self.assertRaises(AdbError):
                    backup.set_backup_dir(bad)
