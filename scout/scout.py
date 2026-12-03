#!/usr/bin/env python3
"""PhD scout: pull sources into SQLite.

Sources: sources.txt (feeds, pages, SmartRecruiters searches) + tracker.csv rows with watch=yes.

  scout.py fetch                                  fetch all sources, print count of new items
  scout.py list [status] [--unscored] [--json]    list items (default status: new)
  scout.py set <id> <status> [note]               status: new|seen|shortlist|applied|rejected|ignore
  scout.py scores <file>                          store worker triage output: JSON [{id,score,reason}]
"""
import csv, difflib, hashlib, html.parser, json, re, sqlite3, sys, time, urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data" / "phd.db"
SOURCES = ROOT / "sources.txt"
TRACKER = ROOT / "tracker.csv"
CATALOG = ROOT / "catalog.csv"
UA = "Mozilla/5.0 (Macintosh) phd-scout/1.0"
STATUSES = {"new", "seen", "shortlist", "applied", "rejected", "ignore"}
KINDS = ("rss", "page", "smartrecruiters")
PHD_TITLE = re.compile(r"\bph\.?d\b|promotion|doktorand|doctoral", re.I)


def db():
    DB.parent.mkdir(exist_ok=True)
    c = sqlite3.connect(DB)
    c.executescript("""
    CREATE TABLE IF NOT EXISTS items(id TEXT PRIMARY KEY, source TEXT, title TEXT, link TEXT,
      summary TEXT, first_seen TEXT, status TEXT DEFAULT 'new', note TEXT DEFAULT '');
    CREATE TABLE IF NOT EXISTS pages(url TEXT PRIMARY KEY, hash TEXT, text TEXT, checked TEXT);""")
    cols = {r[1] for r in c.execute("PRAGMA table_info(items)")}
    for col, typ in (("score", "INTEGER"), ("reason", "TEXT")):  # migration for pre-score DBs
        if col not in cols:
            c.execute(f"ALTER TABLE items ADD COLUMN {col} {typ}")
    return c


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode(r.headers.get_content_charset() or "utf-8", "replace")


def read_sources(path=SOURCES, tracker=TRACKER, catalog=None):
    """sources.txt lines `<kind> <url> [# label]`, plus tracker/catalog rows with watch=yes as pages
    (catalog: jobs_url preferred over url)."""
    out = []
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        body, _, label = line.partition("#")
        kind, url = body.split()[:2]
        if kind not in KINDS:
            raise ValueError(f"bad source kind {kind!r} in: {line}")
        out.append((kind, url, label.strip() or url))
    rows = read_tracker(tracker) + read_tracker(catalog or CATALOG)
    seen = {u for _, u, _ in out}
    for r in rows:
        url = (r.get("jobs_url") or r.get("url") or "").strip()
        # one fetch per url: many groups share a university jobs portal (first label wins)
        if r.get("watch", "").strip().lower() in ("y", "yes", "1") and url and url not in seen:
            seen.add(url)
            out.append(("page", url, target_label(r)))
    return out


def read_tracker(path=TRACKER):
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8-sig") as f:  # -sig: Excel/Numbers prepend a BOM
        return list(csv.DictReader(f))


def target_label(r):
    name = r.get("name") or r.get("group") or ""  # tracker has name, catalog has group
    return " - ".join(x for x in (name.strip(), r.get("institution", "").strip()) if x)


def parse_feed(xml):
    """RSS 2.0 <item> and Atom <entry> -> [(title, link, summary)]."""
    root = ET.fromstring(xml)
    items = []
    for el in root.iter():
        tag = el.tag.rsplit("}", 1)[-1]
        if tag not in ("item", "entry"):
            continue
        f = {}
        for c in el:  # first wins: Atom's first <link> is the page, later ones are pdf/related
            f.setdefault(c.tag.rsplit("}", 1)[-1], c)
        link = f.get("link")
        href = (link.get("href") or link.text or "").strip() if link is not None else ""
        text = lambda k: (f[k].text or "").strip() if k in f else ""
        items.append((text("title"), href, text("description") or text("summary")))
    return items


def parse_smartrecruiters(src):
    """SmartRecruiters postings API JSON -> PhD postings only [(title, link, summary)]."""
    out = []
    for p in json.loads(src).get("content", []):
        if not PHD_TITLE.search(p.get("name", "")):
            continue
        company = p.get("company", {}).get("identifier", "")
        loc = p.get("location", {})
        out.append((p["name"], f"https://jobs.smartrecruiters.com/{company}/{p['id']}",
                    f"{p.get('company', {}).get('name', company)} - {loc.get('city', '')}, "
                    f"{loc.get('country', '')} - released {p.get('releasedDate', '')[:10]}"))
    return out


class _Text(html.parser.HTMLParser):
    def __init__(self):
        super().__init__(); self.out, self.skip = [], 0
    def handle_starttag(self, t, a): self.skip += t in ("script", "style", "noscript")
    def handle_endtag(self, t): self.skip -= t in ("script", "style", "noscript") and self.skip > 0
    def handle_data(self, d):
        if not self.skip and d.strip(): self.out.append(" ".join(d.split()))


def page_text(html_src):
    p = _Text(); p.feed(html_src); return "\n".join(p.out)


def add_item(c, source, title, link, summary):
    iid = hashlib.sha1((link or title).encode()).hexdigest()[:12]
    cur = c.execute("INSERT OR IGNORE INTO items(id,source,title,link,summary,first_seen) VALUES(?,?,?,?,?,?)",
                    (iid, source, title, link, re.sub(r"<[^>]+>", "", summary)[:2000], time.strftime("%F")))
    return cur.rowcount


def watch_page(c, url, label, text):
    """Store page text; on change, add an item holding only the added lines."""
    h = hashlib.sha1(text.encode()).hexdigest()
    row = c.execute("SELECT hash, text FROM pages WHERE url=?", (url,)).fetchone()
    c.execute("INSERT OR REPLACE INTO pages VALUES(?,?,?,?)", (url, h, text, time.strftime("%F %T")))
    if row is None or row[0] == h:
        return 0  # first sight is the baseline, not news
    added = [l[2:] for l in difflib.ndiff(row[1].splitlines(), text.splitlines()) if l.startswith("+ ")]
    if not added:
        return 0
    return add_item(c, label, f"Changed: {label} ({time.strftime('%F')})", f"{url}#{h[:8]}", "\n".join(added))


def fetch():
    c, new, errors = db(), 0, []
    for kind, url, label in read_sources():
        try:
            src = get(url)
            if kind == "rss":
                new += sum(add_item(c, label, *it) for it in parse_feed(src))
            elif kind == "smartrecruiters":
                new += sum(add_item(c, label, *it) for it in parse_smartrecruiters(src))
            else:
                new += watch_page(c, url, label, page_text(src))
        except Exception as e:  # one broken source must not stop the rest
            errors.append(f"{label}: {e}")
    c.commit()
    print(f"{new} new")
    for e in errors:
        print("ERROR", e, file=sys.stderr)
    return 1 if errors else 0


def store_scores(c, text):
    """Worker output -> items.score/reason. Tolerates prose or ``` fences around the JSON array."""
    m = re.search(r"\[.*\]", text, re.S)
    if not m:
        raise ValueError("no JSON array in worker output")
    n = 0
    for r in json.loads(m.group(0)):
        try:  # one malformed row must not discard the batch
            score = max(0, min(10, int(float(r["score"]))))
        except (KeyError, ValueError, TypeError):
            continue
        # score <= 3 is noise: mark seen so it leaves the review list
        n += c.execute("UPDATE items SET score=?, reason=?, status=CASE WHEN ?<=3 AND status='new' "
                       "THEN 'seen' ELSE status END WHERE id=?",
                       (score, str(r.get("reason", ""))[:300], score, str(r["id"]))).rowcount
    c.commit()
    return n


def main(argv):
    cmd = argv[0] if argv else "fetch"
    if cmd == "fetch":
        return fetch()
    if cmd == "list":
        status = next((a for a in argv[1:] if not a.startswith("--")), "new")
        sql = "SELECT id,source,title,link,summary,status,note,score,reason FROM items WHERE status=?"
        sql += " AND score IS NULL" if "--unscored" in argv else ""
        rows = db().execute(sql + " ORDER BY first_seen DESC", (status,)).fetchall()
        keys = ("id", "source", "title", "link", "summary", "status", "note", "score", "reason")
        if "--json" in argv:
            print(json.dumps([dict(zip(keys, r)) for r in rows], indent=1))
        else:
            for r in rows:
                print(f"{r[0]}  [{r[1]}] {r[2]}  score={r[7]}\n              {r[3]}")
        return 0
    if cmd == "set" and len(argv) >= 3 and argv[2] in STATUSES:
        c = db()
        n = c.execute("UPDATE items SET status=?, note=COALESCE(?, note) WHERE id=?",
                      (argv[2], " ".join(argv[3:]) or None, argv[1])).rowcount
        c.commit()
        print("updated" if n else "no such id")
        return 0 if n else 1
    if cmd == "scores" and len(argv) == 2:
        print(f"{store_scores(db(), Path(argv[1]).read_text())} scored")
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
