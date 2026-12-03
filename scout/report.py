#!/usr/bin/env python3
"""Build dashboard.html (+ digests/YYYY-MM-DD.html) from tracker.csv and data/phd.db."""
import datetime as dt, html, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import scout

ACTIVE_APP = {"draft", "sent", "interview", "offer"}
e = lambda s: html.escape(str(s or ""))


def link(text, url):
    return f'<a href="{e(url)}">{e(text)}</a>' if url else e(text)


def table(headers, rows, empty):
    if not rows:
        return f'<p class="empty">{e(empty)}</p>'
    th = "".join(f"<th scope=col>{e(h)}</th>" for h in headers)
    trs = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return f"<table><thead><tr>{th}</tr></thead><tbody>{trs}</tbody></table>"


def days_left(deadline, today):
    try:
        return (dt.date.fromisoformat(deadline.strip()) - today).days
    except ValueError:
        return None


def build(today=None, root=scout.ROOT):
    today = today or dt.date.today()
    t = today.isoformat()
    c = scout.db()
    tracker = scout.read_tracker(root / "tracker.csv")
    apps = [r for r in tracker if r["kind"] == "application"]
    catalog = scout.read_tracker(root / "catalog.csv")
    watched = [{"kind": r["inst_type"] or "group", "name": r["group"], "institution": r["institution"],
                "group": f"{r['country']} - fit {r['fit'] or '?'} - pay {r['pay']}",
                "url": r["jobs_url"] or r["url"], "watch": "yes", "status": "watching", "next_action": ""}
               for r in catalog if r.get("watch", "").lower() in ("y", "yes", "1")]
    targets = [r for r in tracker if r["kind"] != "application"] + watched
    items = c.execute("SELECT id,source,title,link,summary,score,reason,first_seen FROM items "
                      "WHERE status='new' ORDER BY score IS NULL, score DESC, first_seen DESC LIMIT 100").fetchall()
    new_today = [i for i in items if i[7] == t]

    def last_change(url):  # page-watch items link to "<url>#<hash>"
        if not url:
            return None
        return c.execute("SELECT MAX(first_seen) FROM items WHERE link LIKE ?", (url + "#%",)).fetchone()[0]

    # one row per changed watched url (29 urls are shared by several groups, so not per group)
    changes = c.execute("SELECT source, link, summary FROM items WHERE first_seen=? AND title LIKE 'Changed:%'",
                        (t,)).fetchall()
    due = [(days_left(r["deadline"], today), r) for r in apps if r["status"] in ACTIVE_APP | {"to-apply"}]
    due = sorted([(d, r) for d, r in due if d is not None and 0 <= d <= 14], key=lambda x: x[0])

    tiles = [("New items today", len(new_today)),
             ("Unreviewed items", len(items)),
             ("Active applications", sum(r["status"] in ACTIVE_APP for r in apps)),
             ("Targets tracked", len(targets)),
             ("Catalogue groups", len(catalog)),
             ("Target updates today", len(changes)),
             ("Deadlines in 14 days", len(due))]

    item_rows = [[e(i[5] if i[5] is not None else "-"), link(i[2], i[3].split("#")[0]), e(i[1]),
                  e(i[6] or i[4][:160]), e(i[7]), f"<code>{e(i[0])}</code>"] for i in items]
    change_rows = [[link(src, lk.split("#")[0]), e(summary[:300])] for src, lk, summary in changes]
    app_rows = [[link(r["name"], r["url"]), e(r["institution"]), e(r["status"]),
                 e(r["deadline"]) + (f" ({d}d)" if (d := days_left(r["deadline"], today)) is not None else ""),
                 e(r["next_action"])] for r in apps]
    target_rows = [[e(r["kind"]), link(r["name"], r["url"]), e(r["institution"]), e(r["group"]),
                    e(r["status"]), e(r["next_action"]), e(last_change(r["url"]) or "-"),
                    "yes" if r["watch"].strip().lower() in ("y", "yes", "1") else "no"] for r in targets]
    err = root / "data" / "fetch-errors.log"
    errors = err.read_text().strip() if err.exists() else ""

    tile_html = "".join(f'<div class="tile"><div class="n">{n}</div><div class="l">{e(l)}</div></div>'
                        for l, n in tiles)
    due_html = "".join(f"<li><strong>{d}d</strong> - {e(r['name'])} ({e(r['institution'])})</li>" for d, r in due)
    page = f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>PhD hunt - {t}</title>
<style>
:root{{color-scheme:light dark;--bg:#fafaf9;--fg:#1c1917;--mut:#57534e;--line:#e7e5e4;--card:#fff;--acc:#1d4ed8}}
@media(prefers-color-scheme:dark){{:root{{--bg:#1c1917;--fg:#f5f5f4;--mut:#a8a29e;--line:#44403c;--card:#292524;--acc:#93c5fd}}}}
body{{font:15px/1.5 system-ui,sans-serif;background:var(--bg);color:var(--fg);max-width:1100px;margin:2rem auto;padding:0 1rem}}
h1{{margin:0}} h2{{margin-top:2.2rem;border-bottom:1px solid var(--line);padding-bottom:.3rem}}
.sub{{color:var(--mut)}} a{{color:var(--acc)}}
.tiles{{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:.8rem;margin-top:1.2rem}}
.tile{{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:.8rem 1rem}}
.n{{font-size:1.9rem;font-weight:650;font-variant-numeric:tabular-nums}} .l{{color:var(--mut);font-size:.85rem}}
table{{border-collapse:collapse;width:100%;font-size:.9rem}} th,td{{text-align:left;padding:.45rem .5rem;border-bottom:1px solid var(--line);vertical-align:top}}
th{{color:var(--mut);font-weight:600}} .empty{{color:var(--mut);font-style:italic}} pre{{white-space:pre-wrap;color:var(--mut)}}
</style></head><body>
<h1>PhD hunt</h1><div class="sub">{today:%A %d %B %Y} - built {dt.datetime.now():%H:%M} - <a href="catalog.html">full catalogue</a></div>
<div class="tiles">{tile_html}</div>
{"<h2>Deadlines</h2><ul>" + due_html + "</ul>" if due else ""}
<h2>Target updates today</h2>{table(["Watched page", "What was added"], change_rows, "No watched target page changed today.")}
<h2>Unreviewed items</h2>{table(["Score", "Title", "Source", "Why", "Found", "ID"], item_rows, "Nothing waiting for review.")}
<h2>Applications</h2>{table(["Position", "Institution", "Status", "Deadline", "Next action"], app_rows, "No applications yet.")}
<h2>Targets</h2>{table(["Kind", "Name", "Institution", "Group", "Status", "Next action", "Last change", "Watched"], target_rows, "No targets yet.")}
{"<h2>Source errors</h2><pre>" + e(errors) + "</pre>" if errors else ""}
</body></html>"""
    (root / "digests").mkdir(exist_ok=True)
    (root / "digests" / f"{t}.html").write_text(page)
    (root / "dashboard.html").write_text(page)
    return page


def build_catalog(root=scout.ROOT):
    """catalog.html: every catalogue row, filterable by text / watched / country, sortable by column."""
    rows = scout.read_tracker(root / "catalog.csv")
    order = lambda r: (r.get("watch") != "yes", r.get("tier", "C"), -int(r.get("fit") or 0), r["country"], r["institution"])
    rows.sort(key=order)
    countries = sorted({r["country"] for r in rows})
    trs = "".join(
        f'<tr data-w="{e(r.get("watch"))}" data-c="{e(r["country"])}">'
        f'<td>{"●" if r.get("watch") == "yes" else ""}</td><td>{e(r.get("tier"))}</td><td>{e(r["fit"])}</td>'
        f'<td>{e(r["country"])}</td><td>{e(r["institution"])}</td><td>{link(r["group"], r["url"])}</td>'
        f'<td>{e(r["head"])}</td><td>{e(r["topics"].replace(";", ", "))}</td><td>{e(r["pay"])}</td>'
        f'<td>{link("jobs", r["jobs_url"]) if r["jobs_url"] else ""}</td>'
        f'<td title="{e(r.get("check_note"))}">{e(r.get("check"))}</td></tr>' for r in rows)
    opts = "".join(f"<option>{e(c)}</option>" for c in countries)
    n_w = sum(r.get("watch") == "yes" for r in rows)
    page = f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>PhD catalogue</title>
<style>
:root{{color-scheme:light dark;--bg:#fafaf9;--fg:#1c1917;--mut:#57534e;--line:#e7e5e4;--acc:#1d4ed8;--hi:#eef2ff}}
@media(prefers-color-scheme:dark){{:root{{--bg:#1c1917;--fg:#f5f5f4;--mut:#a8a29e;--line:#44403c;--acc:#93c5fd;--hi:#1e293b}}}}
body{{font:14px/1.45 system-ui,sans-serif;background:var(--bg);color:var(--fg);margin:1.5rem;}}
h1{{margin:0 0 .2rem}} .sub{{color:var(--mut);margin-bottom:1rem}} a{{color:var(--acc)}}
.bar{{display:flex;gap:1rem;flex-wrap:wrap;align-items:center;margin-bottom:.8rem;position:sticky;top:0;background:var(--bg);padding:.5rem 0}}
input[type=search]{{padding:.4rem .6rem;min-width:280px;font:inherit}} select{{font:inherit;padding:.3rem}}
table{{border-collapse:collapse;width:100%}} th,td{{text-align:left;padding:.35rem .45rem;border-bottom:1px solid var(--line);vertical-align:top}}
th{{color:var(--mut);cursor:pointer;user-select:none;position:sticky;top:3rem;background:var(--bg)}} tr[data-w=yes]{{background:var(--hi)}}
</style></head><body>
<h1>PhD catalogue</h1>
<div class="sub">{len(rows)} groups - {n_w} watched (●) - tier A/B = institution quality, fit 1-5, pay = typical PhD pay vs a couple's needs. Click a header to sort.</div>
<div class="bar"><label>Filter <input type="search" id="q" placeholder="name, topic, head, city..."></label>
<label><input type="checkbox" id="w"> watched only</label>
<label>Country <select id="c"><option value="">all</option>{opts}</select></label><span id="n" class="sub"></span></div>
<table id="t"><thead><tr><th scope=col>W</th><th scope=col>Tier</th><th scope=col>Fit</th><th scope=col>Ctry</th>
<th scope=col>Institution</th><th scope=col>Group</th><th scope=col>Head</th><th scope=col>Topics</th><th scope=col>Pay</th>
<th scope=col>Jobs</th><th scope=col>Check</th></tr></thead><tbody>{trs}</tbody></table>
<script>
const q=document.getElementById('q'),w=document.getElementById('w'),c=document.getElementById('c'),n=document.getElementById('n'),
      body=document.querySelector('#t tbody');
function f(){{const s=q.value.toLowerCase();let k=0;for(const r of body.rows){{const ok=(!w.checked||r.dataset.w==='yes')&&
 (!c.value||r.dataset.c===c.value)&&r.textContent.toLowerCase().includes(s);r.hidden=!ok;k+=ok}}n.textContent=k+' shown'}}
[q,w,c].forEach(x=>x.addEventListener('input',f));f();
document.querySelectorAll('#t th').forEach((th,i)=>th.addEventListener('click',()=>{{const d=th.dataset.d=th.dataset.d==='1'?'-1':'1';
 [...body.rows].sort((a,b)=>a.cells[i].textContent.localeCompare(b.cells[i].textContent,undefined,{{numeric:true}})*d)
 .forEach(r=>body.appendChild(r))}}));
</script></body></html>"""
    (root / "catalog.html").write_text(page)
    return page


if __name__ == "__main__":
    build()
    build_catalog()
    print(scout.ROOT / "dashboard.html", scout.ROOT / "catalog.html")
