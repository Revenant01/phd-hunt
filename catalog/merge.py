#!/usr/bin/env python3
"""Merge catalog/raw/*.csv (worker output) into catalog.csv: validate, dedupe, add pay band, check links.

Keeps user-edited columns (watch, notes, fit) from an existing catalog.csv when a group reappears.
"""
import concurrent.futures as cf, csv, hashlib, io, re, sys, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW, OUT = ROOT / "catalog" / "raw", ROOT / "catalog.csv"
IN_COLS = ["country", "city", "institution", "inst_type", "group", "head", "topics", "fit", "url", "jobs_url",
           "verified", "notes"]
OUT_COLS = ["id", "country", "city", "institution", "inst_type", "group", "head", "topics", "fit", "pay",
            "url", "jobs_url", "verified", "link_ok", "check", "check_note", "tier", "watch", "notes", "shard"]
# Typical funded-PhD pay vs "enough for a couple" (approx., 2026; check each offer):
PAY = {**dict.fromkeys(["DE", "NL", "BE", "LU", "CH", "AT", "DK", "SE", "NO", "FI"], "good"),
       **dict.fromkeys(["UK", "GB", "IE"], "borderline")}
UA = "Mozilla/5.0 (Macintosh) phd-scout/1.0"


COUNTRY = {"germany": "DE", "netherlands": "NL", "the netherlands": "NL", "belgium": "BE", "luxembourg": "LU",
           "switzerland": "CH", "austria": "AT", "denmark": "DK", "sweden": "SE", "norway": "NO", "finland": "FI",
           "united kingdom": "UK", "uk": "UK", "gb": "UK", "england": "UK", "scotland": "UK", "wales": "UK",
           "northern ireland": "UK", "ireland": "IE", "france": "FR", "italy": "IT", "spain": "ES",
           "portugal": "PT", "poland": "PL", "czechia": "CZ", "czech republic": "CZ", "greece": "GR", "eu": "EU"}


def parse_raw(text, shard):
    """Worker output (CSV mixed with tool logs/prose, quoted or bare header) -> list of dicts.
    Any line starting with a quote is a candidate row; it must have exactly len(IN_COLS) fields."""
    rows, bad = [], []
    lines = [l for l in text.splitlines() if l.startswith('"')]
    for r in csv.reader(lines):
        if not r or r[0].strip().lower() == "country":
            continue
        if len(r) != len(IN_COLS):
            bad.append(f"{shard}: {len(r)} cols: {','.join(r)[:80]}")
            continue
        d = {k: v.strip() for k, v in zip(IN_COLS, r)}
        if not d["institution"] or not d["group"]:
            bad.append(f"{shard}: missing institution/group"); continue
        c = d["country"].strip()
        d["country"] = COUNTRY.get(c.lower(), c.upper() if len(c) == 2 else "")
        if not d["country"]:
            bad.append(f"{shard}: unknown country {c!r}"); continue
        if d["country"] == "GB":
            d["country"] = "UK"
        d["fit"] = d["fit"] if d["fit"] in list("12345") else ""
        for k in ("url", "jobs_url"):
            if d[k] and not re.match(r"https?://", d[k]):
                d[k] = ""
        d["shard"] = shard
        rows.append(d)
    return rows, bad


def key(d):
    return re.sub(r"\W+", "", (d["institution"] + d["group"]).lower())


def gid(d):
    return hashlib.sha1(key(d).encode()).hexdigest()[:8]


def merge(rows, old):
    """Dedupe (first verified row wins), keep the user's watch/notes/fit from the previous catalogue."""
    seen, urls = {}, set()
    for d in sorted(rows, key=lambda d: d["verified"] != "yes"):
        # institution names vary across workers ("TU Dresden" / "Technische Universitaet Dresden"): url dedupes too
        u = re.sub(r"^https?://(www\.)?|/+$", "", d["url"].lower())
        if key(d) in seen or (u and u in urls):
            continue
        seen[key(d)] = d
        urls.add(u)
    out = []
    for k, d in seen.items():
        d["id"] = gid(d)
        # MSCA doctoral networks pay an EU living allowance well above local PhD pay anywhere
        msca = "msca" in (d["group"] + d["notes"] + d["institution"]).lower()
        d["pay"] = "good" if msca else PAY.get(d["country"], "low")
        prev = old.get(d["id"], {})
        d["watch"] = prev.get("watch", "no")
        for col in ("notes", "fit", "check", "check_note"):  # user edits and fact-checks survive a rebuild
            if prev.get(col):
                d[col] = prev[col]
        if prev.get("check") in ("ok", "fixed"):
            d["head"], d["url"] = prev["head"], prev["url"] or d["url"]
        out.append(d)
    rules = load_excludes()
    # not_found = fact-checker found no trace of the group: likely invented, drop it
    out = [d for d in out if not excluded(d, rules) and d.get("check") != "not_found"]
    return sorted(dedupe_people(out), key=lambda d: (d["country"], d["institution"], d["group"]))


EXCLUDE = ROOT / "catalog" / "exclude.txt"
_TRANS = str.maketrans({"ä": "ae", "ö": "oe", "ü": "ue", "ß": "ss", "é": "e", "è": "e", "à": "a", "ç": "c"})


def load_excludes(path=EXCLUDE):
    out = []
    for line in path.read_text().splitlines() if path.exists() else []:
        line = line.split("#")[0].strip()
        if line:
            field, rx = line.split(None, 1)
            out.append((field, re.compile(rx, re.I)))
    return out


def excluded(d, rules):
    return any(rx.search(d.get(f, "")) for f, rx in rules)


def inst_key(s):
    """'Technische Universitaet Chemnitz' == 'TU Chemnitz', 'Leibniz University of Hannover' == '... Hannover'."""
    s = re.sub(r"\(.*?\)", "", s.lower().translate(_TRANS))
    s = s.replace("technische universitaet", "tu").replace("technical university", "tu")
    s = re.sub(r"\b(universitaet|universitat|university|universite|of|the|gmbh|institute of technology)\b", "", s)
    return re.sub(r"\W+", "", s)


def head_key(s):
    s = re.sub(r"\b(prof|dr|ing|habil|rer|nat|ir|phd)\b\.?|-", " ", s.lower().translate(_TRANS))
    return " ".join(s.split())


def dedupe_people(rows):
    """One row per (institution, head): workers list the same chair under several names.
    Keep the best: fact-check ok/fixed, then higher fit, then has a jobs_url."""
    rank = lambda d: (d.get("check") in ("ok", "fixed"), d.get("fit", ""), bool(d.get("jobs_url")))
    best = {}
    for d in rows:
        k = (inst_key(d["institution"]), head_key(d["head"])) if d["head"].strip() else d["id"]
        if k not in best or rank(d) > rank(best[k]):
            best[k] = d
    return [d for d in rows if best.get((inst_key(d["institution"]), head_key(d["head"])) if d["head"].strip()
                                        else d["id"]) is d]


def link_ok(url):
    if not url:
        return ""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=20) as r:
            return str(r.status)
    except urllib.error.HTTPError as e:
        return str(e.code)
    except Exception:
        return "dead"


def check_links(rows):
    """link_ok = status of url; a jobs_url that doesn't load is dropped so watching falls back to url."""
    with cf.ThreadPoolExecutor(16) as ex:
        for d, s in zip(rows, ex.map(link_ok, [d["url"] for d in rows])):
            d["link_ok"] = s
        for d, s in zip(rows, ex.map(link_ok, [d["jobs_url"] for d in rows])):
            if d["jobs_url"] and s != "200":
                d["jobs_url"] = ""


def main():
    rows, bad = [], []
    for f in sorted(RAW.glob("*.csv")):
        r, b = parse_raw(f.read_text(), f.stem)
        rows += r; bad += b
    old = {}
    if OUT.exists():
        with OUT.open(newline="", encoding="utf-8-sig") as f:
            old = {d["id"]: d for d in csv.DictReader(f)}
    out = merge(rows, old)
    check_links(out)
    with OUT.open("w", newline="") as f:
        w = csv.DictWriter(f, OUT_COLS, extrasaction="ignore")
        w.writeheader(); w.writerows(out)
    (RAW / "dropped.log").write_text("\n".join(bad))
    print(f"{len(out)} groups ({len(rows)} rows, {len(bad)} dropped) -> {OUT}")


if __name__ == "__main__":
    sys.exit(main())
