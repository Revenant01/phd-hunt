# How it works

For people who want to read or change the code. Everything is `bash` and standard-library `python3`.

## Data flow

```
sources.txt ─► scout/scout.py fetch ─► data/phd.db (SQLite: items)
tracker.csv, catalog.csv (watch=yes) ─┘        │
                                               ▼
                           bin/triage ─► bin/ask-llm long ─► scout.py scores ─► score, reason per item
                                               │
                                               ▼
                                 scout/report.py ─► dashboard.html, digests/<date>.md
```

`bin/daily` runs the whole chain, then calls `$NOTIFY_CMD`.

## The AI adapter

`bin/ask-llm <fast|long|alt> "<prompt>" [files]` is the only place that talks to an AI. It sources `config.env`, picks `$MODEL` for the role, appends the files' contents to the prompt, and pipes everything into `eval "$LLM_CMD"`. Swap `LLM_CMD` to change provider; no other script needs to change.

## Catalog pipeline

| Step | Script | Input | Output |
|---|---|---|---|
| build | `bin/build-catalog` | `catalog/shards.txt`, `catalog/prompt.txt`, `profile.md` | `catalog/raw/<shard>.csv`, merged by `catalog/merge.py` into `catalog.csv` |
| verify | `bin/verify-catalog` | rows with no `check` | `catalog/verify/*.out.csv`, applied by `catalog/apply_checks.py` |
| select | `catalog/select.py` | `catalog.csv`, `tiers.txt`, `MIN_FIT`, `TIERS_OK` | `watch=yes` on rows that pass all rules |
| openings | `bin/find-openings` | watched rows | items in `data/phd.db`, via `catalog/apply_openings.py` |

Rules for `watch=yes`: `fit >= MIN_FIT`, pay is `good` or `borderline`, tier in `TIERS_OK`, fact-check `ok` or `fixed`. A `watch=yes` you set by hand is never removed, and rebuilds keep your `watch`, `notes` and `fit` edits.

`catalog.csv` columns: id, country, city, institution, inst_type, group, head, topics, fit, pay, url, jobs_url, verified, link_ok, check, check_note, tier, watch, notes, shard.

## Source kinds (`sources.txt`)

- `rss <url>`: each new entry becomes an item.
- `page <url>`: the page is stored; only newly added text becomes an item.
- `smartrecruiters <api url>`: SmartRecruiters postings search; only titles containing PhD/Promotion are kept.

Rows in `tracker.csv` and `catalog.csv` with `watch=yes` are also page-watched (the group's `jobs_url`, else `url`).

## Item statuses

`new`, `seen`, `shortlist`, `applied`, `rejected`, `ignore`. Items scoring 3 or less are marked `seen` automatically. Change one with `python3 scout/scout.py set <id> <status>`.

## Safety design

- Workers get only the prompt and attached files; nothing runs on their output except CSV/JSON parsing.
- `.claude/hooks/guard-secrets.sh` stops Claude Code from reading `config.env` or dotenv files.
- `.gitignore` keeps all personal files out of git.
- Nothing is sent or submitted automatically.

## Tests

```bash
python3 scout/test_scout.py     # scraping, parsing, scoring, report
```

`catalog/select.py` runs a small self-check before it does anything.

## Ideas for contributors

- More source kinds (Atom, JSON APIs, email alerts via IMAP)
- A link-checker for `catalog.csv`
- Example `shards.txt` / `tiers.txt` for other fields
- A GitHub Actions workflow for people without an always-on computer
