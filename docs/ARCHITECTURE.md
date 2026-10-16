# Architecture

Boring on purpose: **Python standard library + Google's adb + vanilla HTML/CSS/JS**.
No pip packages, no npm, no build step. The only thing to keep updated is the
knowledge in `catalog.py`.

```
thor_analyzer.py            CLI entry: starts the server, or runs a headless scan
thoranalyzer/
  adb.py                    find/install adb, devices, pair, connect, mdns, shell, push
  collector.py              ONE read-only shell script pushed to the device → marker-delimited sections
  parsers.py                raw sections → structured snapshot (identity, hardware, apps, library…)
  catalog.py                ★ knowledge base: firmware, variants, app package ids & tiers, vendor keys, sources
  rules.py                  snapshot → findings + score + emulator coverage
  fixes.py                  whitelisted, reversible settings writes (with undo)
  demo.py                   synthetic Thor for demo mode (fixtures/demo_thor.txt)
  emuconfig.py              per-emulator config audit (B-04): on-device key filtering, RetroArch/Dolphin/ARMSX2 checks
  rules_base.py             shared finding() constructor
  updates.py                emulator update checker (B-03): GitHub releases/tags or release JSON, 6 h cache
  hygiene.py                ROM hygiene (B-11): orphan saves, misplaced BIOS, junk, formats, missing .cue/.m3u, duplicates
  esde_systems.py           generated: accepted extensions per ES-DE system (tools/gen_esde_systems.py)
  storage.py                storage analyser (B-12): scan-script section (du), report for the Storage page, findings
  backup.py                 save backup & restore (B-09): plan, tar over exec-out, manifests, in-place restore
  report.py                 Markdown export
  server.py                 http.server JSON API + static files
tools/gen_esde_systems.py   regenerates esde_systems.py from ES-DE's es_systems.xml
web/                        index.html, app.css (Primer tokens), app.js (views, tutorial), theme.js
fixtures/demo_thor.txt      synthetic scan output (same format as the real collector)
tests/                      unittest suite + fake_adb.py (a stand-in adb binary)
```

## Data flow

```
 Thor ──adb push+shell──► collector.SCAN_SCRIPT output
                           │  split_sections()
                           ▼
                     raw {section: text}
                           │  parsers.parse_all()
                           ▼
                       snapshot ──► rules.analyse() ──► findings, score, coverage
                           │                                   │
                           └────────── server /api/scan ◄──────┘ ──► web/app.js
```

## API (localhost only)

| Method | Path | Body | Purpose |
|---|---|---|---|
| GET | `/api/status` | | app + adb version |
| GET | `/api/devices` | | `adb devices -l`, parsed |
| GET | `/api/mdns` | | Wireless-debugging services on the LAN |
| POST | `/api/adb/install` | `{}` | download platform-tools |
| POST | `/api/pair` | `{host, port, code}` | `adb pair` |
| POST | `/api/connect` | `{host, port}` | `adb connect` |
| POST | `/api/disconnect` | `{serial}` | |
| POST | `/api/scan` | `{serial}` | full scan → `{snapshot, analysis}` (serial `demo` = demo device) |
| POST | `/api/fix` / `/api/undo` | `{serial, fix_id}` | apply/revert a whitelisted fix, returns a fresh scan |
| POST | `/api/demo/reset` | `{}` | restore the demo fixture |
| POST | `/api/vendor` | `{serial, key, value}` | set a whitelisted AYN setting (`catalog.VENDOR_CONTROLS`); undo via `/api/undo` with `fix_id: "vendor:<key>"` |
| GET | `/api/updates` | `?serial=&force=1` | compare installed versions with upstream releases (needs a scan; the only call that goes online) |
| GET | `/api/report.md` / `.json` | `?serial=` | export last scan |
| GET | `/api/backup/list` | | backup folder info + backups found in it (manifests) |
| POST | `/api/backup/config` | `{dir}` | set the backup folder (created and write-tested; saved in `~/.local/share/thor-analyzer/config.json`) |
| POST | `/api/backup/plan` | `{serial}` | which save locations exist, their size, which emulators are running (needs a scan) |
| POST | `/api/backup/run` | `{serial}` | stream a tar of the saves → `<dir>/<model>-<serialno>/<timestamp>.tar.gz` + `.json` |
| POST | `/api/backup/restore` | `{serial, file, sources[]}` | safety backup, then write the selected sources back in place |

## Adding a check

1. If it needs new data, add a command to `SCAN_SCRIPT` under a new `s <section>` marker
   and a parser in `parsers.py` (be defensive: return empty values, never raise).
2. Add a function in `rules.py` returning `finding(...)` dicts, and register it in `CHECKS`
   (or extend an existing check). Use `source=` with a key from `catalog.SOURCES`.
3. Add a test in `tests/test_rules.py`. If the data is new, add sample output to
   `fixtures/demo_thor.txt`.

## Adding an app / changing the consensus

Edit `catalog.APPS`: package id → `{name, cat, systems, tier, note, replace}`.
`tier` is one of `recommended | good | fallback | outdated`. An `outdated` app with a
`replace` key produces an "X is outdated" finding automatically.

## Adding a one-click fix

Only stock Android settings that are safe and reversible. Add an entry to `fixes.FIXES`
and reference it from a finding with `fix="<id>"`. Values are restricted to
`[A-Za-z0-9_.-]`, and the namespace must be `system | secure | global`.

## Security model

- Binds 127.0.0.1. `Host` header must be localhost (DNS-rebinding guard).
- POST needs `Content-Type: application/json` (no simple cross-site form posts).
- CSP: scripts only from self. Every device-provided string is HTML-escaped in `app.js` (`esc()`).
- adb is invoked with argv lists (no local shell). Serial/host/port/code are regex-validated.
- Static file serving is confined to `web/` (resolved-path check).
- Backups: restore only accepts archives inside the backup folder, ignores tar members outside
  `sdcard/` or `storage/` or containing `..`, refuses another console's backup, never creates data folders
  for apps that aren't installed, refuses while an involved emulator is running, and always takes a
  safety backup first. Files are overwritten in place (`cat >`), so they keep the emulator's ownership.

## Tests

```bash
python3 -m unittest discover -s tests -t .
```

`tests/test_server.py` starts the real HTTP server with the real `Adb` class pointed at
`tests/fake_adb.py`, so the whole path is exercised without hardware, including
pair/connect validation, scan, fix → undo round-trips and the security guards.
`tests/test_backup.py` sets `FAKE_ROOT` so the fake adb runs the real backup/restore device scripts on a
temporary folder that plays the console's `/`.
