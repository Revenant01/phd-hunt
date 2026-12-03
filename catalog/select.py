#!/usr/bin/env python3
"""Apply the user's 3 rules to catalog.csv and set watch=yes on groups that pass all of them.

  1 relevant field   fit >= MIN_FIT (default 4)
  2 well paid        pay good or borderline (UK/IE stipends: flagged, still watched)
  3 decent group     institution tier in TIERS_OK (default AB; catalog/tiers.txt) and fact-check ok/fixed
Rows that fail are left as they are, so a watch=yes set by hand is never removed.
"""
import csv, os, re, sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CAT, TIERS = ROOT / "catalog.csv", ROOT / "catalog" / "tiers.txt"


def load_tiers(path=TIERS):
    out = []
    for line in path.read_text().splitlines():
        if line.strip() and not line.startswith("#"):
            t, rx = line.split(None, 1)
            out.append((t, re.compile(rx, re.I)))
    return out


def tier(inst, tiers):
    return next((t for t, rx in tiers if rx.search(inst)), "C")


def passes(r, min_fit=int(os.environ.get("MIN_FIT", 4)), tiers_ok=os.environ.get("TIERS_OK", "AB")):
    return (r.get("fit", "0").isdigit() and int(r["fit"]) >= min_fit and r.get("pay") in ("good", "borderline")
            and r.get("tier") in tuple(tiers_ok) and r.get("check") in ("ok", "fixed"))


def main():
    tiers = load_tiers()
    with CAT.open(newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        cols = list(reader.fieldnames) + [c for c in ("tier",) if c not in reader.fieldnames]
        rows = list(reader)
    for r in rows:
        r["tier"] = tier(r["institution"], tiers)
        if passes(r):
            r["watch"] = "yes"
    with CAT.open("w", newline="") as f:
        w = csv.DictWriter(f, cols); w.writeheader(); w.writerows(rows)
    watched = [r for r in rows if r["watch"] == "yes"]
    print(f"{len(watched)} watched of {len(rows)}; tiers {dict(Counter(r['tier'] for r in rows))}")
    print("watched by country:", dict(Counter(r["country"] for r in watched).most_common()))


if __name__ == "__main__":
    t = load_tiers()  # self-check on known spellings
    assert tier("Technische Universitaet Muenchen", t) == "A" and tier("TU Eindhoven", t) == "A"
    assert tier("Universitaet Ulm", t) == "B" and tier("Random College", t) == "C"
    assert not passes({"fit": "5", "pay": "low", "tier": "A", "check": "ok"})
    assert passes({"fit": "3", "pay": "good", "tier": "C", "check": "ok"}, 3, "ABC")
    sys.exit(main())
