#!/usr/bin/env python3
"""Apply catalog/verify/*.out.csv fact-checks to catalog.csv (columns check, check_note; head/url corrected)."""
import csv, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CAT = ROOT / "catalog.csv"
CHECKS = {"ok", "fixed", "moved", "not_found", "unreachable"}


def parse(text):
    lines = [l for l in text.splitlines() if l.startswith('"')]
    out = {}
    for r in csv.reader(lines):
        if len(r) == 5 and r[0] != "id" and r[1].strip() in CHECKS:
            out[r[0].strip()] = {"check": r[1].strip(), "head": r[2].strip(), "url": r[3].strip(), "note": r[4].strip()}
    return out


def apply(rows, checks):
    for r in rows:
        c = checks.get(r["id"])
        if not c:
            continue
        r["check"], r["check_note"] = c["check"], c["note"]
        if c["check"] in ("ok", "fixed"):
            r["head"] = c["head"] or r["head"]
            if c["url"].startswith("http"):
                r["url"] = c["url"]
    return rows


def main():
    checks = {}
    for f in sorted((ROOT / "catalog" / "verify").glob("*.out.csv")):
        checks.update(parse(f.read_text()))
    with CAT.open(newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        cols = list(reader.fieldnames) + [c for c in ("check", "check_note") if c not in reader.fieldnames]
        rows = apply(list(reader), checks)
    with CAT.open("w", newline="") as f:
        w = csv.DictWriter(f, cols); w.writeheader(); w.writerows(rows)
    from collections import Counter
    print(f"{len(checks)} checks applied:", dict(Counter(r.get("check") or "unchecked" for r in rows)))


if __name__ == "__main__":
    sys.exit(main())
