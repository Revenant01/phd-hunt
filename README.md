# phd-hunt

**A free, do-it-yourself assistant for finding PhD positions.** Every evening it checks the places you tell it to (job feeds, professors' pages), asks an AI to score what is new against *your* interests, and shows the best ones on a simple web page. It also helps you build a checklist of research groups worth watching and keeps track of your applications.

It was built for a chip-design PhD search in Europe, but it works for **any field**: you describe yourself in one text file and the rest adapts.

> You do not need to be a programmer. If you can open a terminal and edit a text file, you can use this. See the [step-by-step guide](docs/getting-started.md).

## What it does

```
 sources you choose ──► fetch new items ──► AI scores each 0-10 ──► dashboard.html
 (RSS, pages, job APIs)        │                  ▲                  (open it in your browser)
                               │            your profile.md
 catalog of research groups ───┘      (who you are, what you want)
 (AI-built, AI-checked, you review)
```

| You get | Where |
|---|---|
| A daily list of new positions, ranked by how well they fit you | `dashboard.html` |
| A checklist of relevant research groups in your countries | `catalog.csv` |
| A tracker for applications and professors to contact | `tracker.csv` (a plain spreadsheet) |
| Optional: an AI helper (Claude Code) that drafts emails and letters | `CLAUDE.md`, `.claude/` |

Everything stays on **your** computer. Your profile, tracker and drafts are never uploaded to GitHub (see `.gitignore`).

## Quick start (about 15 minutes)

You need: a Mac or Linux computer, `python3`, `git`, and access to one AI command-line tool (see [choosing an AI](docs/getting-started.md#2-choose-your-ai)).

```bash
git clone https://github.com/Revenant01/phd-hunt.git
cd phd-hunt
bin/init                  # creates your own config.env, profile.md, tracker.csv, sources.txt
```

1. Open `config.env` and set up your AI (one line; examples inside).
2. Open `profile.md` and describe your field, topics and must-haves. This is the most important file.
3. Test your AI: `bin/ask-llm fast "say hello"`
4. Run it: `bin/daily`, then open `dashboard.html` in your browser.
5. Make it automatic: add `0 19 * * * /full/path/to/phd-hunt/bin/daily` with `crontab -e`.

Optional, later: build the group checklist with `bin/build-catalog`. Details in the [guide](docs/getting-started.md).

## Documentation

- [Getting started](docs/getting-started.md): full beginner walkthrough, AI options, scheduling, troubleshooting.
- [Customize it for your field](docs/customize.md): profile, sources, regions, tiers, strictness.
- [How it works](docs/how-it-works.md): files, scripts and data flow, for people who want to change things.

## Honest limits

- **The AI makes mistakes.** Scores, group names and professor names can be wrong. Always open the link and read the real posting before you write to anyone.
- Some job sites (jobs.ac.uk, FindAPhD, EURAXESS) block scripts. Use their email alerts instead.
- Scraping can raise false alarms (cookie banners, date widgets).
- Free AI plans have rate limits; lower the number of parallel workers if you hit errors.
- Never scrape LinkedIn: it breaks their terms and can get your account banned. This project does not.
- Nothing is ever emailed or submitted for you.

## Contributing

Ideas and fixes are welcome. Open an issue, or send a pull request. Good first contributions: example `shards.txt` / `tiers.txt` for other fields, new feed types, notifier recipes, translations of the docs. Never commit your own `profile.md`, tracker or CV.

## License

MIT. See [LICENSE](LICENSE).
