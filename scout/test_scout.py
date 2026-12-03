import json, sqlite3, sys, tempfile, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import scout

RSS = """<rss><channel><item><title>PhD in ML</title><link>https://x/1</link>
<description>&lt;b&gt;Funded&lt;/b&gt;</description></item></channel></rss>"""
ATOM = """<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>Paper</title>
<link href="https://y/2"/><summary>abs</summary></entry></feed>"""


class T(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        scout.DB = Path(self.tmp.name) / "t.db"

    def tearDown(self):
        self.tmp.cleanup()

    def test_feeds(self):
        self.assertEqual(scout.parse_feed(RSS), [("PhD in ML", "https://x/1", "<b>Funded</b>")])
        self.assertEqual(scout.parse_feed(ATOM), [("Paper", "https://y/2", "abs")])

    def test_dedupe_and_html_strip(self):
        c = scout.db()
        self.assertEqual(scout.add_item(c, "s", "t", "https://x/1", "<b>Funded</b>"), 1)
        self.assertEqual(scout.add_item(c, "s", "t", "https://x/1", "again"), 0)
        self.assertEqual(c.execute("SELECT summary FROM items").fetchone()[0], "Funded")

    def test_page_watch_reports_only_additions(self):
        c = scout.db()
        self.assertEqual(scout.watch_page(c, "u", "Lab", "a\nb"), 0)   # baseline
        self.assertEqual(scout.watch_page(c, "u", "Lab", "a\nb"), 0)   # unchanged
        self.assertEqual(scout.watch_page(c, "u", "Lab", "a\nb\nOpen PhD position"), 1)
        self.assertEqual(c.execute("SELECT summary FROM items").fetchone()[0], "Open PhD position")
        self.assertEqual(scout.watch_page(c, "u", "Lab", "a"), 0)       # removals only: no item

    def test_page_text_drops_scripts(self):
        self.assertEqual(scout.page_text("<p>Hi</p><script>x=1</script><p>there</p>"), "Hi\nthere")

    def test_sources_and_tracker_watch(self):
        p, t, none = Path(self.tmp.name) / "s.txt", Path(self.tmp.name) / "t.csv", Path(self.tmp.name) / "absent.csv"
        p.write_text("# c\n\nrss https://a  # A\npage https://b\n")
        self.assertEqual(scout.read_sources(p, t, none), [("rss", "https://a", "A"), ("page", "https://b", "https://b")])
        t.write_text("kind,name,institution,url,watch\nprofessor,Prof X,TU D,https://lab,yes\n"
                     "chair,Y,Z,https://y,no\nchair,No URL,Z,,yes\n")
        self.assertEqual(scout.read_sources(p, t, none)[-1], ("page", "https://lab", "Prof X - TU D"))
        self.assertEqual(len(scout.read_sources(p, t, t)), 3)  # same file twice: deduped
        cat = Path(self.tmp.name) / "c.csv"
        cat.write_text("group,institution,url,jobs_url,watch\nMICAS,KU Leuven,https://m,https://m/jobs,yes\n")
        self.assertEqual(scout.read_sources(p, t, cat)[-1], ("page", "https://m/jobs", "MICAS - KU Leuven"))
        p.write_text("ftp x\n")
        self.assertRaises(ValueError, scout.read_sources, p, t, none)

    def test_smartrecruiters_keeps_phd_only(self):
        src = ('{"content":[{"id":"1","name":"PhD - Agentic AI","company":{"identifier":"BoschGroup","name":"Bosch"},'
               '"location":{"city":"Dresden","country":"de"},"releasedDate":"2026-07-24T13:47:27Z"},'
               '{"id":"2","name":"Pflichtpraktikum","company":{"identifier":"BoschGroup"},"location":{}}]}')
        self.assertEqual(scout.parse_smartrecruiters(src), [("PhD - Agentic AI", "https://jobs.smartrecruiters.com/BoschGroup/1",
                                                             "Bosch - Dresden, de - released 2026-07-24")])

    def test_scores_tolerate_fences_clamp_and_auto_seen(self):
        c = scout.db()
        scout.add_item(c, "s", "good", "https://g", "")
        scout.add_item(c, "s", "bad", "https://b", "")
        ids = dict(c.execute("SELECT title,id FROM items"))
        out = f'Here:\n```json\n[{{"id":"{ids["good"]}","score":15,"reason":"fit"}},{{"id":"{ids["bad"]}","score":2}}]\n```'
        self.assertEqual(scout.store_scores(c, out), 2)
        self.assertEqual(dict(c.execute("SELECT title, score||status FROM items")), {"good": "10new", "bad": "2seen"})
        self.assertRaises(ValueError, scout.store_scores, c, "sorry, no json")

    def test_report_renders_escaped(self):
        import report
        root = Path(self.tmp.name)
        (root / "data").mkdir()
        (root / "tracker.csv").write_text(
            "kind,name,institution,group,url,watch,status,deadline,next_action,notes,added\n"
            "application,PhD <x>,TU D,,https://p,no,sent,2026-12-05,,,\n"
            "professor,Prof Y,KU L,MICAS,https://lab,yes,watching,,,,\n")
        c = scout.db()
        scout.watch_page(c, "https://lab", "Prof Y", "a"); scout.watch_page(c, "https://lab", "Prof Y", "a\nNew PhD!")
        c.commit()
        import datetime as dt
        page = report.build(dt.date.today(), root)
        self.assertIn("PhD &lt;x&gt;", page)          # escaped
        self.assertIn("New PhD!", page)              # target update shown
        self.assertTrue((root / "dashboard.html").exists())

    def test_scores_skip_malformed_rows(self):
        c = scout.db()
        for t in ("a", "b", "c"):
            scout.add_item(c, "s", t, f"https://{t}", "")
        ids = dict(c.execute("SELECT title,id FROM items"))
        out = json.dumps([{"id": ids["a"], "score": "7.5"}, {"id": ids["b"]}, {"id": ids["c"], "score": "high"}])
        self.assertEqual(scout.store_scores(c, out), 1)  # a stored (7), b and c skipped, batch not lost
        self.assertEqual(c.execute("SELECT score FROM items WHERE title='a'").fetchone()[0], 7)

    def test_tracker_reads_excel_bom(self):
        p = Path(self.tmp.name) / "t.csv"
        p.write_bytes("kind,name\napplication,X\n".encode("utf-8-sig"))
        self.assertEqual(scout.read_tracker(p)[0]["kind"], "application")

    def test_report_counts_shared_page_once(self):
        import report, datetime as dt
        root = Path(self.tmp.name)
        (root / "data").mkdir()
        (root / "tracker.csv").write_text(
            "kind,name,institution,group,url,watch,status,deadline,next_action,notes,added\n"
            "professor,Prof A,TU E,,https://jobs,yes,watching,,,,\n"
            "professor,Prof B,TU E,,https://jobs,yes,watching,,,,\n")
        c = scout.db()
        scout.watch_page(c, "https://jobs", "Prof A", "a"); scout.watch_page(c, "https://jobs", "Prof A", "a\nnew job")
        c.commit()
        page = report.build(dt.date.today(), root)
        self.assertIn('<div class="n">1</div><div class="l">Target updates today', page)


if __name__ == "__main__":
    unittest.main()
