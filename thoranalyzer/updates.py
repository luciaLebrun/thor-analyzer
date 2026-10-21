"""Emulator update checker (backlog B-03).

Compares the versionName of installed apps with the latest upstream release.
Runs only when the user asks (it is the one feature that goes online), caches
answers for 6 hours, and never affects the optimisation score.

Upstream sources (see catalog.UPDATE_SOURCES):
    github       GitHub "latest release" (falls back to the newest pre-release)
    github_tags  newest tag matching a pattern (Dolphin has no GitHub releases)
    json         a GitHub-release-shaped JSON document (Eden's own server)
    frozen       upstream no longer publishes Android builds; nothing is fetched
"""

from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

from . import __version__
from .adb import APP_DIR
from .catalog import APPS, UPDATE_SOURCES

CACHE_FILE = APP_DIR / "cache" / "releases.json"
CACHE_TTL = 6 * 3600
STORE_INSTALLERS = {"com.android.vending"}
OBTAINIUM = {"dev.imranr.obtainium", "dev.imranr.obtainium.fdroid"}
NUM_RE = re.compile(r"\d+(?:[.\-_]\d+)*")


class UpdateError(Exception):
    pass


class RateLimited(UpdateError):
    pass


class NotFound(UpdateError):
    pass


# ----------------------------------------------------------------------------- versions
def parse_version(text: str | None) -> tuple[int, ...] | None:
    """'v1.22.2' -> (1,22,2); 'cmod_v13.1' -> (13,1); '2026-04-27' -> (2026,4,27);
    '0.8.0.rc2' -> (0,8,0); 'latest' -> None."""
    m = NUM_RE.search(text or "")
    if not m:
        return None
    return tuple(int(p) for p in re.split(r"[.\-_]", m.group(0)) if p != "")


def compare(installed: str | None, latest: str | None) -> str | None:
    """'update' | 'current' | 'newer', or None when the versions aren't comparable."""
    a, b = parse_version(installed), parse_version(latest)
    if not a or not b:
        return None
    # Different numbering schemes (e.g. '296' vs '2126.2', or a date vs a semver): refuse to guess.
    if len(str(a[0])) != len(str(b[0])) and max(a[0], b[0]) > 99:
        return None
    n = max(len(a), len(b))
    a, b = a + (0,) * (n - len(a)), b + (0,) * (n - len(b))
    return "update" if a < b else "newer" if a > b else "current"


# ----------------------------------------------------------------------------- fetching
def http_get_json(url: str, token: str | None = None):
    headers = {"User-Agent": f"thor-analyzer/{__version__}", "Accept": "application/vnd.github+json"}
    if token and "api.github.com" in url:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return json.loads(resp.read().decode("utf-8", "replace"))
    except urllib.error.HTTPError as e:
        if e.code in (403, 429) and e.headers.get("X-RateLimit-Remaining") == "0":
            reset = e.headers.get("X-RateLimit-Reset")
            when = datetime.fromtimestamp(int(reset)).strftime("%H:%M") if reset and reset.isdigit() else "later"
            raise RateLimited(f"GitHub rate limit reached (resets at {when}). Set GITHUB_TOKEN to raise the limit.") from e
        if e.code == 404:
            raise NotFound("not found") from e
        raise UpdateError(f"HTTP {e.code}") from e
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise UpdateError(f"network error: {getattr(e, 'reason', e)}") from e
    except ValueError as e:
        raise UpdateError("invalid JSON") from e


def _release(d: dict) -> dict:
    assets = [{"name": a.get("name") or "", "url": a.get("browser_download_url") or "", "size": a.get("size"),
               "digest": a.get("digest")}
              for a in d.get("assets") or [] if (a.get("name") or "").lower().endswith(".apk")]
    return {"tag": d.get("tag_name") or "", "name": d.get("name") or d.get("tag_name") or "",
            "url": d.get("html_url") or "", "published": (d.get("published_at") or d.get("created_at") or "")[:10],
            "prerelease": bool(d.get("prerelease")), "assets": assets}


def fetch_latest(source: dict, get=http_get_json, token: str | None = None) -> dict:
    try:
        return _fetch_latest(source, get, token)
    except UpdateError:
        raise
    except (TypeError, AttributeError, KeyError, ValueError) as e:  # upstream changed its JSON shape
        raise UpdateError("unexpected response from upstream") from e


def _fetch_latest(source: dict, get, token: str | None) -> dict:
    kind = source["type"]
    if kind == "github":
        repo = source["repo"]
        try:
            return _release(get(f"https://api.github.com/repos/{repo}/releases/latest", token))
        except NotFound:  # only pre-releases published: take the newest one
            items = get(f"https://api.github.com/repos/{repo}/releases?per_page=5", token)
            items = [r for r in items if not r.get("draft")]
            if not items:
                raise UpdateError("no releases published")
            return _release(items[0])
    if kind == "github_tags":
        repo, pattern = source["repo"], re.compile(source.get("pattern", r".*"))
        tags = [t["name"] for t in get(f"https://api.github.com/repos/{repo}/tags?per_page=100", token)
                if pattern.match(t.get("name", ""))]
        if not tags:
            raise UpdateError("no matching tags")
        best = max(tags, key=lambda t: parse_version(t) or ())
        return {"tag": best, "name": best, "url": f"https://github.com/{repo}/releases/tag/{best}",
                "published": "", "prerelease": False}
    if kind == "json":
        return _release(get(source["url"], None))
    raise UpdateError(f"unknown source type {kind}")


# ----------------------------------------------------------------------------- cache
def _source_key(src: dict) -> str:
    return f'{src["type"]}:{src.get("repo") or src.get("url")}'


class Cache:
    def __init__(self, path: Path | None = CACHE_FILE):
        self.path = path
        self.data: dict = {}
        if path and path.exists():
            try:
                self.data = json.loads(path.read_text())
            except (OSError, ValueError):
                self.data = {}

    def get(self, key: str, max_age: float) -> dict | None:
        e = self.data.get(key)
        return e["release"] if e and time.time() - e["at"] < max_age else None

    def stale(self, key: str) -> dict | None:
        e = self.data.get(key)
        return e["release"] if e else None

    def put(self, key: str, release: dict) -> None:
        self.data[key] = {"at": time.time(), "release": release}

    def save(self) -> None:
        if not self.path:
            return
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps(self.data))
        except OSError:
            pass


# ----------------------------------------------------------------------------- main entry
def _date(s: str | None) -> str:
    return (s or "")[:10]


def check(apps: list[dict], force: bool = False, get=http_get_json, cache: Cache | None = None,
          token: str | None = None) -> dict:
    """Return {"checked_at", "rows", "errors", "summary"} for every tracked installed app."""
    token = token if token is not None else (os.environ.get("THOR_ANALYZER_GITHUB_TOKEN") or os.environ.get("GITHUB_TOKEN"))
    cache = cache if cache is not None else Cache()
    rows, todo = [], {}
    has_obtainium = any(a["package"] in OBTAINIUM for a in apps)

    for app in apps:
        src = UPDATE_SOURCES.get(app["package"])
        if not src:
            continue
        meta = APPS.get(app["package"], {})
        row = {"package": app["package"], "name": meta.get("name", app["package"]),
               "installed": app.get("version_name") or "", "installed_on": _date(app.get("last_update")),
               "installer": app.get("installer"), "nightly": bool(src.get("nightly")),
               "latest": None, "released": None, "url": None, "status": "unknown", "note": ""}
        if src.get("type") == "frozen":
            # Upstream stopped publishing Android builds: nothing to fetch, but the user should know.
            row.update(status="frozen", note=src["note"])
        elif app.get("installer") in STORE_INSTALLERS:
            row.update(status="store", note="Updated automatically by the Play Store")
        else:
            todo.setdefault(_source_key(src), (src, []))[1].append(row)
        rows.append(row)

    errors: list[str] = []
    results: dict[str, dict | Exception] = {}
    pending = []
    for key, (src, _) in todo.items():
        hit = None if force else cache.get(key, CACHE_TTL)
        if hit:
            results[key] = hit
        else:
            pending.append((key, src))

    rate_limited = None
    if pending:
        with ThreadPoolExecutor(max_workers=6) as pool:
            futures = {key: pool.submit(fetch_latest, src, get, token) for key, src in pending}
        for key, fut in futures.items():
            try:
                results[key] = fut.result()
                cache.put(key, results[key])
            except RateLimited as e:
                rate_limited = str(e)
                results[key] = cache.stale(key) or e
            except UpdateError as e:
                results[key] = cache.stale(key) or e
        cache.save()
    if rate_limited:
        errors.append(rate_limited)

    for key, (src, group) in todo.items():
        rel = results.get(key)
        for row in group:
            if isinstance(rel, Exception) or rel is None:
                row.update(status="error", note=f"Couldn't check: {rel}")
                continue
            row.update(latest=rel["tag"], released=rel["published"] or None, url=rel["url"])
            verdict = compare(row["installed"], rel["tag"])
            if verdict is None and rel["published"] and row["installed_on"]:
                # Rolling tags ('latest') or exotic schemes: fall back to dates.
                verdict = "maybe" if rel["published"] > row["installed_on"] else "current"
            row["status"] = verdict or "unknown"
            row["note"] = _note(row, has_obtainium)

    order = {"update": 0, "maybe": 1, "frozen": 2, "error": 3, "unknown": 4, "newer": 5, "current": 6, "store": 7}
    rows.sort(key=lambda r: (order[r["status"]], r["name"].lower()))
    summary = {s: sum(1 for r in rows if r["status"] == s) for s in order}
    return {"checked_at": int(time.time()), "rows": rows, "errors": errors, "summary": summary,
            "has_obtainium": has_obtainium, "authenticated": bool(token)}


def _note(row: dict, has_obtainium: bool) -> str:
    s = row["status"]
    if s == "newer":
        return "Installed build is newer than the latest published release (pre-release, or the project moved)."
    if s == "maybe":
        return "This project uses rolling builds; a release was published after your last update."
    if s == "current" and row["nightly"]:
        return "Nightly build, at or ahead of the latest stable release."
    if s != "update":
        return ""
    if row["installer"] in OBTAINIUM:
        return "Open Obtainium and tap Update."
    return ("Download the APK from the release page." if not has_obtainium
            else "Download the APK from the release page, or add it to Obtainium.")
