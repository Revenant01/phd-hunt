# PhD hunt assistant

Goal: find, track and apply to PhD positions that fit `profile.md`.

## Roles
- **Claude = orchestrator.** Judges fit and writes anything that goes out (emails, motivation letters). Reads short worker outputs, not raw pages.
- **Workers = cheap LLM via `bin/ask-llm <fast|long|alt> "<prompt>" [files]`** (see `config.env`, skill `delegate`). Bulk reading, extraction and first-pass scoring go to workers.

## Files
- `tracker.csv` - source of truth for applications and targets. Columns: kind,name,institution,group,url,watch,status,deadline,next_action,notes,added. `watch=yes` -> url is page-watched every run.
- `catalog.csv` - checklist of groups/chairs/companies, built by `bin/build-catalog`, checked by `bin/verify-catalog`, filtered by `python3 catalog/select.py`.
- `sources.txt` - feeds and job searches. `data/phd.db` - scraped items (`python3 scout/scout.py fetch|list|set|scores`).
- `dashboard.html` - rebuilt by `python3 scout/report.py`. `drafts/` - outgoing text, never sent without the user's OK.
- `bin/daily` on a timer: fetch -> score -> dashboard -> notify. Job boards that block scripts arrive as email alerts, read by `/phd-scan`.

## Personal data
- `profile.md` may be sent to workers (no phone/email). `cv.md` (full CV) is never attached to workers.

## Rules
- Never scrape LinkedIn.
- Never send an email or submit an application without the user's explicit OK on the final text.
- Never invent facts about a position or supervisor; cite the link.
- Never read `config.env` or dotenv files (a hook blocks it).
- Tests: `python3 scout/test_scout.py`.
