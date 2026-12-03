---
name: phd-scan
description: Run a PhD hunt scan - fetch sources, read job-alert emails from Gmail, triage new items with cheap workers, and report what to act on. Use when the user says scan, check for new PhDs, what's new, or daily review.
---

# PhD scan

1. **Fetch.** `python3 scout/scout.py fetch` (needs network to the hosts in `sources.txt`).
2. **Gmail alerts.** Search with the Gmail MCP: `label:phd-alerts newer_than:2d`, or if that label doesn't exist, `(from:jobs.ac.uk OR from:findaphd.com OR from:euraxess OR from:academicpositions) newer_than:2d`. Save the message bodies to `data/alerts.txt`. Have the **fast** role extract `title | university | supervisor | deadline | funding | link`, one row per position, then add each row with `python3 -c "import sys; sys.path.insert(0,'scout'); import scout; c=scout.db(); scout.add_item(c,'email',TITLE,LINK,SUMMARY); c.commit()"`.
3. **Triage.** `python3 scout/scout.py list new --json > data/new.json`, then have the **long** role score it against `profile.md` (see `delegate`). If today's `digests/YYYY-MM-DD.md` exists, reuse it.
4. **Report** to the user: items scoring 7+, with deadline and link; source errors from `data/fetch-errors.log`.
5. **Update status** only on the user's word: `python3 scout/scout.py set <id> shortlist|ignore|...`. Mark the rest `seen`.

Never email or apply without the user's OK on the final text.
