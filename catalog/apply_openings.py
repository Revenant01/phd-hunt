#!/usr/bin/env python3
"""catalog/openings/*.out.csv -> items in data/phd.db (source 'opening') + catalog/openings/summary.csv.

Each open/standing position becomes one item (deduped by link), so the normal scoring and dashboard apply.
"""
import csv, sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scout"))
import scout

COLS = ["id", "title", "link", "deadline", "start", "funding", "requirements", "status", "note"]
STATUS = {"open", "standing", "none", "unreachable"}


def parse(text):
    out = []
    for r in csv.reader(l for l in text.splitlines() if l.startswith('"')):
        if len(r) == len(COLS) and r[0] != "id" and r[7].strip() in STATUS:
            out.append({k: v.strip() for k, v in zip(COLS, r)})
    return out


def main():
    cat = {r["id"]: r for r in scout.read_tracker(ROOT / "catalog.csv")}
    rows = []
    for f in sorted((ROOT / "catalog" / "openings").glob("*.out.csv")):
        rows += [r for r in parse(f.read_text()) if r["id"] in cat]
    c, added = scout.db(), 0
    for r in rows:
        if r["status"] not in ("open", "standing") or not r["link"].startswith("http"):
            continue
        g = cat[r["id"]]
        src = f"opening: {g['group'][:60]} - {g['institution'][:40]}"
        title = r["title"] if r["status"] == "open" else f"[standing call] {g['group']} ({g['head']})"
        summary = (f"{g['institution']} / {g['group']} / head {g['head']} | status {r['status']} | deadline {r['deadline']}"
                   f" | start {r['start']} | funding {r['funding']} | req {r['requirements']} | {r['note']}"
                   f" | group topics {g['topics']} | catalog {r['id']}")
        added += scout.add_item(c, src, title, r["link"], summary)
    c.commit()
    with (ROOT / "catalog" / "openings" / "summary.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, COLS); w.writeheader(); w.writerows(rows)
    seen = {r["id"] for r in rows}
    watched = [i for i, g in cat.items() if g.get("watch") == "yes"]
    print(f"{len(rows)} rows from {len(seen)}/{len(watched)} watched groups; status {dict(Counter(r['status'] for r in rows))};"
          f" {added} new items")
    missing = [cat[i]["group"] for i in watched if i not in seen]
    if missing:
        print(f"{len(missing)} groups not reported:", "; ".join(m[:40] for m in missing[:15]))


if __name__ == "__main__":
    sys.exit(main())
