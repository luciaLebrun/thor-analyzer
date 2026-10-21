import hashlib
import io
import os
import stat
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests.apkfactory import apk, manifest
from thoranalyzer import installer
from thoranalyzer.adb import Adb
from thoranalyzer.catalog import UPDATE_SOURCES
from thoranalyzer.installer import InstallError

FAKE_ADB = Path(__file__).resolve().parent / "fake_adb.py"
A = lambda *names: {"tag": "x", "assets": [{"name": n, "url": f"https://github.com/o/r/releases/download/x/{n}",
                                             "size": 1, "digest": None} for n in names]}


class ManifestTest(unittest.TestCase):
    def test_utf16_and_utf8_pools(self):
        for utf8 in (False, True):
            m = installer.parse_axml(manifest("com.armsx2", 1754, "2.8.3", min_sdk=33, utf8=utf8))
            self.assertEqual(m, {"package": "com.armsx2", "version_code": 1754, "version_name": "2.8.3", "min_sdk": 33})

    def test_obfuscated_attribute_names_use_resource_ids(self):
        m = installer.parse_axml(manifest("org.ppsspp.ppsspp", 12001, "1.20.4", named_attrs=False))
        self.assertEqual((m["version_code"], m["version_name"]), (12001, "1.20.4"))

    def test_not_an_apk(self):
        with tempfile.NamedTemporaryFile(suffix=".apk") as f:
            f.write(b"not a zip")
            f.flush()
            with self.assertRaises(InstallError):
                installer.apk_manifest(Path(f.name))


class ChooseAssetTest(unittest.TestCase):
    """Asset lists copied from the real releases on 2026-10-16."""

    def pick(self, pkg, release, version="1.0", sdk=33):
        app = {"package": pkg, "version_name": version}
        return installer.choose_asset(pkg, UPDATE_SOURCES.get(pkg, {}), release, app, sdk)["name"]

    def test_sdk_tagged_builds(self):
        rel = A("ARMSX2-2.8.3-a11-armv8.2-sdk30.apk", "ARMSX2-2.8.3-a13-armv8.2-sdk33.apk",
                "ARMSX2-2.8.3-a15-armv8.2-sdk35.apk", "ARMSX2-2.8.3-legacy-armv8.0-sdk26.apk")
        self.assertEqual(self.pick("com.armsx2", rel), "ARMSX2-2.8.3-a13-armv8.2-sdk33.apk")
        self.assertEqual(self.pick("com.armsx2", rel, sdk=35), "ARMSX2-2.8.3-a15-armv8.2-sdk35.apk")

    def test_abi_and_flavour_splits(self):
        obt = A("app-arm64-v8a-fdroid-release.apk", "app-arm64-v8a-release.apk", "app-armeabi-v7a-release.apk",
                "app-fdroid-release.apk", "app-release.apk", "app-x86_64-release.apk")
        self.assertEqual(self.pick("dev.imranr.obtainium", obt), "app-arm64-v8a-release.apk")
        self.assertEqual(self.pick("dev.imranr.obtainium.fdroid", obt), "app-arm64-v8a-fdroid-release.apk")
        self.assertEqual(self.pick("app.gamenative", A("gamenative-v1.3.0-legacy-xr.apk", "gamenative-v1.3.0.apk")),
                         "gamenative-v1.3.0.apk")
        self.assertEqual(self.pick("org.citron.citron_emu", A("app-mainline-release.apk", "Citron-28560-Android-8.Elite-Lyb.apk")),
                         "app-mainline-release.apk")
        self.assertEqual(self.pick("com.winlator.ludashi", A("ludashi-build.apk", "Redmagic_build.apk", "vanilla-build.apk")),
                         "vanilla-build.apk")
        self.assertEqual(self.pick("com.limelight", A("app-nonRoot-release.apk", "app-root-release.apk")), "app-nonRoot-release.apk")
        self.assertEqual(self.pick("gamehub.lite", A("GameHub-Lite-v5.1.8-alt-antutu.apk", "GameHub-Lite-v5.1.8-pubg.apk",
                                                     "GameHub-Lite-v5.1.8.apk")), "GameHub-Lite-v5.1.8.apk")

    def test_installed_flavour_is_kept(self):
        rel = A("azahar-android-googleplay-2126.2.apk", "azahar-android-vanilla-2126.2.apk")
        self.assertEqual(self.pick("org.azahar_emu.azahar", rel, "2124.3"), "azahar-android-vanilla-2126.2.apk")
        self.assertEqual(self.pick("org.azahar_emu.azahar", rel, "2124.3-googleplay"), "azahar-android-googleplay-2126.2.apk")
        eden = A("Eden-Android-v0.2.1-chromeos.apk", "Eden-Android-v0.2.1-legacy.apk", "Eden-Android-v0.2.1-optimized.apk",
                 "Eden-Android-v0.2.1-standard.apk")
        self.assertEqual(self.pick("dev.eden.eden_emulator", eden, "v0.2.0"), "Eden-Android-v0.2.1-standard.apk")

    def test_apks_hosted_outside_github(self):
        ra = installer.choose_asset("com.retroarch.aarch64", UPDATE_SOURCES["com.retroarch.aarch64"], {"tag": "v1.22.3"},
                                    {"package": "com.retroarch.aarch64"}, 33)
        self.assertEqual(ra["url"], "https://buildbot.libretro.com/stable/1.22.3/android/RetroArch_aarch64.apk")
        dol = installer.choose_asset("org.dolphinemu.dolphinemu", UPDATE_SOURCES["org.dolphinemu.dolphinemu"], {"tag": "2612"},
                                     {"package": "org.dolphinemu.dolphinemu"}, 33)
        self.assertEqual(dol["url"], "https://dl.dolphin-emu.org/releases/2612/dolphin-2612.apk")

    def test_nothing_fits(self):
        with self.assertRaises(InstallError):
            self.pick("com.armsx2", A("ARMSX2-x86_64.apk", "ARMSX2-source.tar.xz"))


class FakeResponse(io.BytesIO):
    def __init__(self, data, url):
        super().__init__(data)
        self.url, self.headers = url, {"Content-Length": str(len(data))}

    def geturl(self):
        return self.url

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class DownloadTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dest = Path(self.tmp.name) / "a.apk"
        self.data = apk("com.armsx2", 1754, "2.8.3")

    def tearDown(self):
        self.tmp.cleanup()

    def asset(self, **kw):
        return {"name": "a.apk", "url": "https://github.com/o/r/releases/download/x/a.apk", "size": len(self.data),
                "digest": "sha256:" + hashlib.sha256(self.data).hexdigest(), **kw}

    def opener(self, final_url="https://release-assets.githubusercontent.com/x"):
        return lambda req, timeout=None: FakeResponse(self.data, final_url)

    def test_ok_with_progress(self):
        seen = []
        installer.download(self.asset(), self.dest, progress=lambda d, t: seen.append((d, t)), opener=self.opener())
        self.assertEqual(self.dest.read_bytes(), self.data)
        self.assertEqual(seen[-1], (len(self.data), len(self.data)))

    def test_refusals(self):
        cases = [(self.asset(url="https://evil.example/a.apk"), self.opener(), "Refusing"),
                 (self.asset(url="http://github.com/a.apk"), self.opener(), "Refusing"),
                 (self.asset(), self.opener("https://evil.example/x"), "redirected"),
                 (self.asset(size=5), self.opener(), "incomplete"),
                 (self.asset(digest="sha256:" + "0" * 64), self.opener(), "checksum")]
        for asset, opener, msg in cases:
            with self.assertRaisesRegex(InstallError, msg):
                installer.download(asset, self.dest, opener=opener)
            self.assertFalse(self.dest.exists())
            self.assertFalse(self.dest.with_suffix(".apk.part").exists())


class CheckApkTest(unittest.TestCase):
    def check(self, data, app):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "a.apk"
            p.write_bytes(data)
            return installer.check_apk(p, app)

    def test_ok(self):
        m = self.check(apk("com.armsx2", 1800, "2.8.4"), {"package": "com.armsx2", "version_code": 1754, "version_name": "2.8.3"})
        self.assertEqual(m["version_name"], "2.8.4")

    def test_refusals(self):
        app = {"package": "com.armsx2", "version_code": 1754, "version_name": "2.8.3"}
        with self.assertRaisesRegex(InstallError, "not com.armsx2"):
            self.check(apk("com.evil", 9999, "9"), app)
        with self.assertRaisesRegex(InstallError, "already installed"):
            self.check(apk("com.armsx2", 1754, "2.8.3"), app)
        with self.assertRaisesRegex(InstallError, "older than the installed"):
            self.check(apk("com.armsx2", 1700, "2.7.0"), app)

    def test_project_renumbered_its_builds(self):
        # The real case on the user's Thor: ARMSX2 2.6.1 = 88790155, 2.8.3 = 1754.
        app = {"package": "com.armsx2", "version_code": 88790155, "version_name": "2.6.1"}
        with self.assertRaisesRegex(InstallError, "changed its internal numbering"):
            self.check(apk("com.armsx2", 1754, "2.8.3"), app)


class InstallTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        FAKE_ADB.chmod(FAKE_ADB.stat().st_mode | stat.S_IXUSR)

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.env = mock.patch.dict(os.environ, {"FAKE_ADB_STATE": str(Path(self.tmp.name) / "s.json"),
                                                "FAKE_INSTALL_PACKAGE": "com.armsx2", "FAKE_INSTALL_VERSION": "2.8.4"})
        self.env.start()
        self.apk = Path(self.tmp.name) / "a.apk"
        self.apk.write_bytes(apk("com.armsx2", 1800, "2.8.4"))

    def tearDown(self):
        self.env.stop()
        self.tmp.cleanup()

    def test_success_keeps_data(self):
        r = installer.install(Adb(str(FAKE_ADB)), "FAKE123", {"package": "com.armsx2"}, self.apk)
        self.assertEqual((r["before"]["version_name"], r["after"]["version_name"]), ("2.6.1", "2.8.4"))
        self.assertTrue(r["data_kept"])

    def test_android_refusals_are_explained(self):
        with mock.patch.dict(os.environ, {"FAKE_INSTALL_OUTPUT": "Failure [INSTALL_FAILED_UPDATE_INCOMPATIBLE: Package com.armsx2 signatures do not match]"}):
            with self.assertRaisesRegex(InstallError, "signed by someone else"):
                installer.install(Adb(str(FAKE_ADB)), "FAKE123", {"package": "com.armsx2"}, self.apk)
        with self.assertRaisesRegex(InstallError, "Invalid package"):
            installer.install(Adb(str(FAKE_ADB)), "FAKE123", {"package": "com.x; reboot"}, self.apk)

    def test_parse_install_output(self):
        installer.parse_install_output("Performing Streamed Install\nSuccess\n")
        with self.assertRaisesRegex(InstallError, "Android refused the install \\(INSTALL_FAILED_WEIRD\\)"):
            installer.parse_install_output("Failure [INSTALL_FAILED_WEIRD]")
        with self.assertRaisesRegex(InstallError, "Play Protect"):
            installer.parse_install_output("Failure [INSTALL_FAILED_VERIFICATION_FAILURE]")
