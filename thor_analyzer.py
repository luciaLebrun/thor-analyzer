#!/usr/bin/env python3
"""Start Thor Analyzer and open it in the browser.

    python3 thor_analyzer.py            # http://127.0.0.1:8642
    python3 thor_analyzer.py --port 9000 --no-browser
    python3 thor_analyzer.py --scan demo --markdown   # headless report to stdout
"""

import argparse
import json
import sys
import threading
import webbrowser

from thoranalyzer import __version__
from thoranalyzer.server import State, make_server


def headless(serial: str, markdown: bool) -> int:
    from thoranalyzer import report
    from thoranalyzer.adb import AdbError

    state = State()
    try:
        res = state.scan(serial)
    except AdbError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    if markdown:
        print(report.to_markdown(res["snapshot"], res["analysis"]))
    else:
        print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Analyse an AYN Thor over adb.")
    ap.add_argument("--port", type=int, default=8642)
    ap.add_argument("--host", default="127.0.0.1", help="interface to bind (default: localhost only)")
    ap.add_argument("--no-browser", action="store_true", help="don't open the browser automatically")
    ap.add_argument("--verbose", action="store_true", help="log HTTP requests")
    ap.add_argument("--scan", metavar="SERIAL", help="run one scan without the UI ('demo' for sample data)")
    ap.add_argument("--markdown", action="store_true", help="with --scan: print a Markdown report instead of JSON")
    ap.add_argument("--version", action="version", version=f"Thor Analyzer {__version__}")
    args = ap.parse_args()

    if args.scan is not None:
        if not args.scan:
            print("error: --scan needs a device serial (see 'adb devices') or 'demo'", file=sys.stderr)
            return 2
        return headless(args.scan, args.markdown)

    try:
        srv = make_server(args.host, args.port, verbose=args.verbose)
    except OSError as e:
        print(f"Could not start on port {args.port}: {e}. Try --port 8643.", file=sys.stderr)
        return 1
    url = f"http://127.0.0.1:{args.port}/"
    print(f"Thor Analyzer {__version__} running at {url}  (Ctrl+C to stop)")
    if not args.no_browser:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nBye!")
    finally:
        srv.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
