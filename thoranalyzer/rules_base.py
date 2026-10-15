"""Shared finding constructor (used by rules.py and emuconfig.py)."""


def finding(id, category, title, status, severity="low", current=None, recommended=None,
            why="", how=None, source=None, fix=None, inferred=False):
    return {
        "id": id, "category": category, "title": title, "status": status, "severity": severity,
        "current": current, "recommended": recommended, "why": why, "how": how or [],
        "source": source, "fix": fix, "inferred": inferred,
    }
