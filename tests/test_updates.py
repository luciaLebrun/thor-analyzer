import unittest
from unittest import mock

from thoranalyzer import updates
from thoranalyzer.updates import Cache, NotFound, RateLimited, UpdateError, check, compare, parse_version

RELEASES = {
    "https://api.github.com/repos/libretro/RetroArch/releases/latest": {"tag_name": "v1.22.2", "html_url": "https://x/ra", "published_at": "2025-11-20T00:00:00Z"},
    "https://api.github.com/repos/ARMSX2/ARMSX2/releases/latest": {"tag_name": "2.8.3", "html_url": "https://x/armsx2", "published_at": "2026-10-11T00:00:00Z"},
    "https://api.github.com/repos/iisu-network/iiSU/releases/latest": {"tag_name": "0.0.7.4", "html_url": "https://x/iisu", "published_at": "2026-07-31T00:00:00Z"},
    "https://api.github.com/repos/rafaelvcaetano/melonDS-android/releases/latest": {"tag_name": "2.0.1", "published_at": "2026-05-06T00:00:00Z"},
    "https://api.github.com/repos/stenzek/duckstation/releases/latest": {"tag_name": "latest", "published_at": "2026-10-13T00:00:00Z"},
    "https://api.github.com/repos/dolphin-emu/dolphin/tags?per_page=100": [{"name": "2606"}, {"name": "2609"}, {"name": "5.0"}, {"name": "beta-x"}],
    "https://stable.eden-emu.dev/latest/release.json": {"tag_name": "v0.2.1", "html_url": "https://git.eden/v0.2.1"},
    "https://api.github.com/repos/azahar-emu/azahar/releases?per_page=5": [{"draft": True, "tag_name": "9999"}, {"tag_name": "2126.2", "prerelease": True}],
}


class FakeGet:
    def __init__(self, fail=None):
        self.calls, self.fail = [], fail or {}

    def __call__(self, url, token=None):
        self.calls.append(url)
        if url in self.fail:
            raise self.fail[url]
        if url not in RELEASES:
            raise NotFound("not found")
        return RELEASES[url]


def app(pkg, version, installer="com.android.packageinstaller", last_update="2026-09-01 10:00:00"):
    return {"package": pkg, "version_name": version, "installer": installer, "last_update": last_update}


REAL_THOR_APPS = [  # versions captured from the user's Thor on 2026-10-15
    app("com.retroarch", "1.22.2_GIT"),
    app("com.armsx2", "2.6.1"),
    app("com.iisulauncher", "0.1.6.1"),
    app("me.magnum.melonds.nightly", "2.0.1 (ae8790b) GH (NIGHTLY)"),
    app("org.dolphinemu.dolphinemu", "2606"),
    app("com.discord", "345.9 - Stable", installer="com.android.vending"),  # untracked
]


class VersionTest(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(parse_version("v1.22.2"), (1, 22, 2))
        self.assertEqual(parse_version("cmod_v13.1"), (13, 1))
        self.assertEqual(parse_version("2026-04-27"), (2026, 4, 27))
        self.assertEqual(parse_version("0.8.0.rc2"), (0, 8, 0))
        self.assertEqual(parse_version("1.22.2_GIT"), (1, 22, 2))
        self.assertIsNone(parse_version("latest"))

    def test_compare(self):
        self.assertEqual(compare("1.22.2_GIT", "v1.22.2"), "current")
        self.assertEqual(compare("2606", "2609"), "update")
        self.assertEqual(compare("0.1.6.1", "0.0.7.4"), "newer")
        self.assertEqual(compare("2.6", "2.6.0"), "current")
        self.assertIsNone(compare("296", "2126.2"))        # different schemes: don't guess
        self.assertIsNone(compare("20251112", "1.2"))
        self.assertIsNone(compare("1.0", "latest"))


class CheckTest(unittest.TestCase):
    def run_check(self, apps, **kw):
        kw.setdefault("cache", Cache(None))
        kw.setdefault("get", FakeGet())
        return check(apps, token="", **kw)

    def test_real_thor_apps(self):
        res = self.run_check(REAL_THOR_APPS)
        rows = {r["package"]: r for r in res["rows"]}
        self.assertNotIn("com.discord", rows)
        self.assertEqual(rows["com.retroarch"]["status"], "current")
        self.assertEqual(rows["com.armsx2"]["status"], "update")
        self.assertEqual(rows["com.armsx2"]["latest"], "2.8.3")
        self.assertIn("Download the APK", rows["com.armsx2"]["note"])
        self.assertEqual(rows["com.iisulauncher"]["status"], "newer")
        self.assertEqual(rows["me.magnum.melonds.nightly"]["status"], "current")
        self.assertIn("Nightly", rows["me.magnum.melonds.nightly"]["note"])
        self.assertEqual(rows["org.dolphinemu.dolphinemu"]["latest"], "2609")
        self.assertEqual(rows["org.dolphinemu.dolphinemu"]["status"], "update")
        self.assertEqual(res["summary"]["update"], 2)
        self.assertEqual(res["rows"][0]["status"], "update")  # updates sorted first
        self.assertFalse(res["has_obtainium"])

    def test_play_store_apps_are_not_fetched(self):
        get = FakeGet()
        res = self.run_check([app("com.retroarch", "1.0", installer="com.android.vending")], get=get)
        self.assertEqual(res["rows"][0]["status"], "store")
        self.assertEqual(get.calls, [])

    def test_rolling_release_uses_dates(self):
        rolling = {"test.rolling": {"type": "github", "repo": "stenzek/duckstation"}}  # 'latest' tag
        with mock.patch.dict(updates.UPDATE_SOURCES, rolling):
            res = self.run_check([app("test.rolling", "0.1-9999", last_update="2026-09-01 10:00:00")])
            self.assertEqual(res["rows"][0]["status"], "maybe")
            res = self.run_check([app("test.rolling", "0.1-9999", last_update="2026-10-14 10:00:00")])
            self.assertEqual(res["rows"][0]["status"], "current")

    def test_frozen_android_app_is_not_fetched(self):
        # DuckStation's GitHub releases are desktop-only; comparing them gave false "update" hits.
        get = FakeGet()
        res = self.run_check([app("com.github.stenzek.duckstation", "0.1-8000", installer="com.android.vending")], get=get)
        row = res["rows"][0]
        self.assertEqual(row["status"], "frozen")
        self.assertIn("May 2025", row["note"])
        self.assertEqual(res["summary"]["frozen"], 1)
        self.assertEqual(get.calls, [])

    def test_json_source_and_prerelease_fallback(self):
        res = self.run_check([app("dev.eden.eden_emulator", "v0.2.0"), app("org.azahar_emu.azahar", "2124.3")])
        rows = {r["package"]: r for r in res["rows"]}
        self.assertEqual(rows["dev.eden.eden_emulator"]["status"], "update")
        self.assertEqual(rows["org.azahar_emu.azahar"]["latest"], "2126.2")  # no /latest -> newest non-draft

    def test_obtainium_hint(self):
        res = self.run_check([app("com.armsx2", "2.6.1", installer="dev.imranr.obtainium"),
                              app("dev.imranr.obtainium", "1.6.17", installer="com.android.packageinstaller")])
        rows = {r["package"]: r for r in res["rows"]}
        self.assertEqual(rows["com.armsx2"]["note"], "Open Obtainium and tap Update.")
        self.assertTrue(res["has_obtainium"])

    def test_cache_and_force(self):
        cache, get = Cache(None), FakeGet()
        self.run_check([app("com.armsx2", "2.6.1")], cache=cache, get=get)
        self.run_check([app("com.armsx2", "2.6.1")], cache=cache, get=get)
        self.assertEqual(len(get.calls), 1)
        self.run_check([app("com.armsx2", "2.6.1")], cache=cache, get=get, force=True)
        self.assertEqual(len(get.calls), 2)

    def test_shared_repo_fetched_once(self):
        get = FakeGet()
        self.run_check([app("com.retroarch", "1.22.2"), app("com.retroarch.aarch64", "1.21.0")], get=get)
        self.assertEqual(len(get.calls), 1)

    def test_rate_limit_uses_stale_cache(self):
        url = "https://api.github.com/repos/ARMSX2/ARMSX2/releases/latest"
        cache = Cache(None)
        cache.data["github:ARMSX2/ARMSX2"] = {"at": 0, "release": {"tag": "2.7.0", "name": "", "url": "", "published": "", "prerelease": False}}
        res = self.run_check([app("com.armsx2", "2.6.1")], cache=cache,
                             get=FakeGet(fail={url: RateLimited("GitHub rate limit reached (resets at 21:00).")}))
        self.assertEqual(res["rows"][0]["latest"], "2.7.0")
        self.assertIn("rate limit", res["errors"][0])

    def test_network_error_reported_per_row(self):
        res = self.run_check([app("com.armsx2", "2.6.1")],
                             get=FakeGet(fail={"https://api.github.com/repos/ARMSX2/ARMSX2/releases/latest": UpdateError("network error: offline")}))
        self.assertEqual(res["rows"][0]["status"], "error")
        self.assertIn("offline", res["rows"][0]["note"])

    def test_malformed_upstream_does_not_crash(self):
        get = lambda url, token=None: {"unexpected": "shape"} if "tags" in url else "garbage"
        res = self.run_check([app("org.dolphinemu.dolphinemu", "2606"), app("com.armsx2", "2.6.1")], get=get)
        self.assertEqual({r["status"] for r in res["rows"]}, {"error"})
        self.assertIn("unexpected response", res["rows"][0]["note"])

    def test_cache_file_roundtrip(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "sub" / "releases.json"
            c = Cache(path)
            c.put("k", {"tag": "1"})
            c.save()
            self.assertEqual(Cache(path).get("k", 60), {"tag": "1"})


if __name__ == "__main__":
    unittest.main()
