"""Shared finding constructor (used by rules.py, emuconfig.py, hygiene.py and storage.py)."""

MAX_DETAILS = 40


def finding(id, category, title, status, severity="low", current=None, recommended=None,
            why="", how=None, source=None, fix=None, inferred=False, details=None):
    """`details` is an optional list of short lines (e.g. the files concerned), capped for the UI."""
    details = list(details or [])
    if len(details) > MAX_DETAILS:
        details = details[:MAX_DETAILS] + [f"… and {len(details) - MAX_DETAILS} more"]
    return {
        "id": id, "category": category, "title": title, "status": status, "severity": severity,
        "current": current, "recommended": recommended, "why": why, "how": how or [],
        "source": source, "fix": fix, "inferred": inferred, "details": details,
    }
