"""Local web server: JSON API + static UI. Python standard library only.

Binds to 127.0.0.1 by default. Because the API can run adb commands, it also
rejects requests whose Host header is not localhost (DNS-rebinding guard) and
only accepts JSON bodies on POST (blocks simple cross-site form posts).
"""

from __future__ import annotations

import json
import mimetypes
import os
import re
import time
import urllib.parse
import urllib.request
import threading
import traceback
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from . import __version__, backup, catalog, collector, fixes, installer, parsers, report, rules, updates
from .adb import Adb, AdbError, install_platform_tools
from .demo import DEMO_SERIAL, DemoDevice

WEB_DIR = Path(__file__).resolve().parent.parent / "web"
ALLOWED_HOSTS = {"127.0.0.1", "localhost", "[::1]"}


class State:
    def __init__(self, adb: Adb | None = None, update_get=None, update_cache=None, backup_root=None,
                 download_opener=None):
        self.adb = adb or Adb()
        self.update_get = update_get or updates.http_get_json   # injectable for tests (no network)
        self.update_cache = update_cache
        self.backup_root = backup_root   # None -> the folder chosen in the UI (backup.backup_dir())
        self.download_opener = download_opener or urllib.request.urlopen   # injectable for tests
        self.jobs: dict[tuple[str, str], dict] = {}   # (serial, package) -> install job (B-25)
        self.install_lock = threading.Lock()          # one adb install at a time
        self.demo = DemoDevice()
        self.reports: dict[str, dict] = {}   # serial -> {"snapshot", "analysis"}
        self.undo: dict[tuple[str, str], list] = {}
        self.lock = threading.Lock()

    def backend(self, serial: str):
        return self.demo if serial == DEMO_SERIAL else fixes.AdbSettings(self.adb, serial)

    def backup_dir(self):
        return self.backup_root or backup.backup_dir()

    def snapshot_for_backup(self, serial: str) -> dict:
        if serial == DEMO_SERIAL:
            raise AdbError("Backups need a real console: the demo has no saves to copy.")
        rep = self.reports.get(serial)
        if not rep:
            raise AdbError("Run a scan first")
        return rep["snapshot"]

    # ------------------------------------------------------------ installs (B-25)
    def install_target(self, serial: str, package: str):
        if serial == DEMO_SERIAL:
            raise AdbError("Installing updates needs a real console.")
        rep = self.reports.get(serial)
        if not rep:
            raise AdbError("Run a scan first")
        app = next((a for a in rep["snapshot"]["apps"] if a["package"] == package), None)
        src = catalog.UPDATE_SOURCES.get(package)
        if not app or not src or src.get("type") == "frozen":
            raise AdbError("Thor Analyzer can't update this app")
        if app.get("installer") in updates.STORE_INSTALLERS:
            raise AdbError("This app is updated by the Play Store")
        return app, src, rep["snapshot"]["identity"].get("sdk") or 0

    def latest_asset(self, package: str, src: dict, app: dict, sdk: int):
        token = os.environ.get("THOR_ANALYZER_GITHUB_TOKEN") or os.environ.get("GITHUB_TOKEN")
        try:
            release = updates.fetch_latest(src, get=self.update_get, token=token)
        except updates.UpdateError as e:
            raise AdbError(f"Couldn't read the latest release: {e}") from e
        return release, installer.choose_asset(package, src, release, app, sdk)

    def prepare_install(self, serial: str, package: str) -> dict:
        app, src, sdk = self.install_target(serial, package)
        release, asset = self.latest_asset(package, src, app, sdk)
        return {"package": package, "name": catalog.APPS.get(package, {}).get("name", package),
                "installed": app.get("version_name"), "latest": release["tag"], "file": asset["name"],
                "size": asset.get("size"), "host": urllib.parse.urlparse(asset["url"]).hostname}

    def start_install(self, serial: str, package: str) -> dict:
        app, src, sdk = self.install_target(serial, package)
        key = (serial, package)
        if self.jobs.get(key, {}).get("phase") in ("starting", "downloading", "checking", "installing"):
            raise AdbError("This update is already running")
        job = {"package": package, "name": catalog.APPS.get(package, {}).get("name", package), "phase": "starting",
               "done": 0, "total": 0, "error": None, "result": None, "started": int(time.time())}
        self.jobs[key] = job
        threading.Thread(target=self._run_install, args=(serial, app, src, sdk, job), daemon=True).start()
        return job

    def _run_install(self, serial: str, app: dict, src: dict, sdk: int, job: dict) -> None:
        dest = None
        try:
            release, asset = self.latest_asset(app["package"], src, app, sdk)
            job.update(phase="downloading", file=asset["name"], total=asset.get("size") or 0)
            safe = re.sub(r"[^A-Za-z0-9._-]+", "_", f'{app["package"]}-{release["tag"]}-{asset["name"]}')
            dest = installer.download(asset, installer.CACHE_DIR / safe,
                                      progress=lambda d, t: job.update(done=d, total=t), opener=self.download_opener)
            job["phase"] = "checking"
            manifest = installer.check_apk(dest, app)
            job["phase"] = "installing"
            with self.install_lock:
                res = installer.install(self.adb, serial, app, dest)
            job.update(phase="done", result={**res, "version": manifest["version_name"]})
        except AdbError as e:
            job.update(phase="error", error=str(e))
        except Exception as e:  # pragma: no cover - keep the job visible instead of a silent thread death
            traceback.print_exc()
            job.update(phase="error", error=f"Internal error: {e}")
        finally:
            if dest:
                dest.unlink(missing_ok=True)   # the APK isn't needed after the attempt

    def scan(self, serial: str) -> dict:
        raw = self.demo.collect() if serial == DEMO_SERIAL else collector.collect(self.adb, serial)
        snapshot = parsers.parse_all(raw)
        analysis = rules.analyse(snapshot)
        result = {"serial": serial, "demo": serial == DEMO_SERIAL, "snapshot": snapshot, "analysis": analysis}
        self.reports[serial] = result
        return result


class Handler(BaseHTTPRequestHandler):
    server_version = f"ThorAnalyzer/{__version__}"
    state: State  # injected by make_server

    # ------------------------------------------------------------ plumbing
    def log_message(self, fmt, *args):
        if self.server.verbose:  # type: ignore[attr-defined]
            super().log_message(fmt, *args)

    def _host_ok(self) -> bool:
        host = self.headers.get("Host") or ""
        name = host.split("]")[0] + "]" if host.startswith("[") else host.split(":")[0]
        return name in ALLOWED_HOSTS

    def _send(self, status: int, body: bytes, ctype: str, extra: dict | None = None):
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def _json(self, data, status: int = 200):
        self._send(status, json.dumps(data, ensure_ascii=False).encode(), "application/json; charset=utf-8")

    def _error(self, message: str, status: int = 400):
        self._json({"error": message}, status)

    def _body(self) -> dict:
        if "application/json" not in (self.headers.get("Content-Type") or ""):
            raise AdbError("POST bodies must be JSON")
        length = int(self.headers.get("Content-Length") or 0)
        if length > 64 * 1024:
            raise AdbError("Request too large")
        data = json.loads(self.rfile.read(length) or b"{}")
        if not isinstance(data, dict):
            raise AdbError("Expected a JSON object")
        return data

    # ------------------------------------------------------------ routing
    def do_GET(self):
        if not self._host_ok():
            return self._error("Forbidden host", 403)
        url = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(url.query).items()}
        try:
            if url.path == "/api/status":
                return self._json(self.api_status())
            if url.path == "/api/devices":
                return self._json({"devices": self.api_devices()})
            if url.path == "/api/mdns":
                return self._json({"services": self.state.adb.mdns_services()})
            if url.path == "/api/updates":
                rep = self.state.reports.get(q.get("serial", ""))
                if not rep:
                    return self._error("Run a scan first", 404)
                cache = self.state.update_cache if self.state.update_cache is not None else updates.Cache()
                rep["updates"] = updates.check(rep["snapshot"]["apps"], force=q.get("force") == "1",
                                               get=self.state.update_get, cache=cache)
                return self._json(rep["updates"])
            if url.path == "/api/install/status":
                serial = q.get("serial", "")
                return self._json({"jobs": [j for (s, _), j in self.state.jobs.items() if s == serial]})
            if url.path == "/api/backup/list":
                info = backup.dir_info() if self.state.backup_root is None else {"dir": str(self.state.backup_root)}
                return self._json({**info, "backups": backup.list_backups(self.state.backup_dir())})
            if url.path in ("/api/report.md", "/api/report.json"):
                rep = self.state.reports.get(q.get("serial", ""))
                if not rep:
                    return self._error("Run a scan first", 404)
                if url.path.endswith(".md"):
                    body = report.to_markdown(rep["snapshot"], rep["analysis"], updates=rep.get("updates")).encode()
                    return self._send(200, body, "text/markdown; charset=utf-8",
                                      {"Content-Disposition": 'attachment; filename="thor-report.md"'})
                return self._send(200, json.dumps(rep, indent=2, ensure_ascii=False).encode(), "application/json",
                                  {"Content-Disposition": 'attachment; filename="thor-report.json"'})
            return self.serve_static(url.path)
        except AdbError as e:
            return self._error(str(e))
        except Exception as e:  # pragma: no cover - last-resort guard
            traceback.print_exc()
            return self._error(f"Internal error: {e}", 500)

    def do_POST(self):
        if not self._host_ok():
            return self._error("Forbidden host", 403)
        path = urlparse(self.path).path
        try:
            body = self._body()
            st = self.state
            if path == "/api/adb/install":
                with st.lock:
                    st.adb = Adb(install_platform_tools())
                return self._json(self.api_status())
            if path == "/api/connect":
                return self._json({"message": st.adb.connect(body.get("host", ""), body.get("port"))})
            if path == "/api/pair":
                return self._json({"message": st.adb.pair(body.get("host", ""), body.get("port"), str(body.get("code", "")))})
            if path == "/api/disconnect":
                return self._json({"message": st.adb.disconnect(body.get("serial", ""))})
            if path == "/api/scan":
                serial = body.get("serial", "")
                if serial != DEMO_SERIAL:
                    dev = next((d for d in st.adb.devices() if d["serial"] == serial), None)
                    if not dev:
                        raise AdbError("Device not found. Is it still connected?")
                    if dev["state"] != "device":
                        raise AdbError(f"Device is '{dev['state']}'. Accept the USB debugging prompt on the Thor.")
                with st.lock:
                    return self._json(st.scan(serial))
            if path in ("/api/fix", "/api/undo"):
                serial, fix_id = body.get("serial", ""), body.get("fix_id", "")
                with st.lock:
                    backend = st.backend(serial)
                    if path == "/api/fix":
                        st.undo[(serial, fix_id)] = fixes.apply_fix(backend, fix_id)
                    else:
                        prev = st.undo.pop((serial, fix_id), None)
                        if prev is None:
                            raise AdbError("Nothing to undo")
                        fixes.revert(backend, prev)
                    result = st.scan(serial)
                result["undo_available"] = [f for (s, f) in st.undo if s == serial]
                return self._json(result)
            if path == "/api/vendor":
                serial, key, value = body.get("serial", ""), body.get("key", ""), str(body.get("value", ""))
                with st.lock:
                    st.undo[(serial, f"vendor:{key}")] = fixes.set_vendor(st.backend(serial), key, value)
                    result = st.scan(serial)
                result["undo_available"] = [f for (s, f) in st.undo if s == serial]
                return self._json(result)
            if path == "/api/install/prepare":
                return self._json(st.prepare_install(body.get("serial", ""), str(body.get("package", ""))))
            if path == "/api/install":
                return self._json(st.start_install(body.get("serial", ""), str(body.get("package", ""))))
            if path == "/api/backup/config":
                backup.set_backup_dir(str(body.get("dir", "")))
                return self._json({**backup.dir_info(), "backups": backup.list_backups()})
            if path in ("/api/backup/plan", "/api/backup/run", "/api/backup/restore"):
                serial = body.get("serial", "")
                snap = st.snapshot_for_backup(serial)
                with st.lock:
                    if path.endswith("plan"):
                        return self._json(backup.plan(st.adb, serial, snap))
                    if path.endswith("run"):
                        return self._json(backup.run(st.adb, serial, snap, st.backup_dir()))
                    sources = body.get("sources")
                    if not isinstance(sources, list) or not all(isinstance(x, str) for x in sources):
                        raise AdbError("sources must be a list of ids")
                    return self._json(backup.restore(st.adb, serial, snap, str(body.get("file", "")), sources,
                                                     st.backup_dir()))
            if path == "/api/demo/reset":
                st.demo.reset()
                st.undo = {k: v for k, v in st.undo.items() if k[0] != DEMO_SERIAL}
                return self._json({"ok": True})
            return self._error("Not found", 404)
        except (AdbError, json.JSONDecodeError) as e:
            return self._error(str(e))
        except Exception as e:  # pragma: no cover
            traceback.print_exc()
            return self._error(f"Internal error: {e}", 500)

    # ------------------------------------------------------------ handlers
    def api_status(self) -> dict:
        adb = self.state.adb
        info = {"version": __version__, "adb": None}
        if adb.available:
            try:
                info["adb"] = {"path": adb.path, "version": adb.version()}
            except AdbError as e:
                info["adb"] = {"path": adb.path, "version": None, "error": str(e)}
        return info

    def api_devices(self) -> list[dict]:
        return self.state.adb.devices() if self.state.adb.available else []

    def serve_static(self, path: str):
        if path in ("", "/"):
            path = "/index.html"
        target = (WEB_DIR / path.lstrip("/")).resolve()
        if WEB_DIR not in target.parents or not target.is_file():
            return self._error("Not found", 404)
        ctype = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype in ("application/javascript", "image/svg+xml"):
            ctype += "; charset=utf-8"
        self._send(200, target.read_bytes(), ctype, {
            "Content-Security-Policy": "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; script-src 'self'; frame-ancestors 'none'",
        })


def make_server(host: str = "127.0.0.1", port: int = 8642, state: State | None = None, verbose: bool = False):
    handler = type("BoundHandler", (Handler,), {"state": state or State()})
    srv = ThreadingHTTPServer((host, port), handler)
    srv.verbose = verbose  # type: ignore[attr-defined]
    srv.daemon_threads = True
    return srv
