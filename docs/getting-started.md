# Getting started

A complete walkthrough for beginners. Each step says what to type and what you should see.

## 0. What you need

| Need | Check with | Get it |
|---|---|---|
| A terminal (Mac: Terminal app; Linux: any) | | built in |
| Python 3 | `python3 --version` | python.org, or `brew install python` on Mac |
| Git | `git --version` | `brew install git` / `sudo apt install git` |
| An AI command-line tool | see step 2 | see step 2 |

Windows users: use WSL (Windows Subsystem for Linux) and follow the Linux steps.

## 1. Download the project

```bash
git clone https://github.com/Revenant01/phd-hunt.git
cd phd-hunt
bin/init
```

`bin/init` copies the example files to the names the tools use. It never overwrites a file you already edited. You now have:

| File | Purpose | Edit it? |
|---|---|---|
| `config.env` | which AI to use, how strict to be | yes |
| `profile.md` | who you are and what you want | **yes, most important** |
| `sources.txt` | feeds and pages to watch | yes |
| `tracker.csv` | your applications (open in Excel/Numbers) | yes |

These four are listed in `.gitignore`, so they stay private even if you later push your own copy.

## 2. Choose your AI

The scripts talk to an AI by running one command that reads text on stdin and prints an answer. You choose that command in `config.env` as `LLM_CMD`. Pick **one**:

| Option | Cost | Web access (needed for the catalog) | Notes |
|---|---|---|---|
| **Claude Code CLI** (`claude -p`) | needs a Claude plan | yes | default in `config.env` |
| **opencode** | free with some university or provider accounts | yes | use `examples/opencode.json` |
| **Ollama** (local models) | free | no | fine for daily scoring, cannot build the catalog |

Three *roles* map to three models, so you can use a cheap model for simple work: `MODEL_FAST` (extracting), `MODEL_LONG` (long documents, scoring, research), `MODEL_ALT` (second opinion). They can all be the same model.

Test it:

```bash
bin/ask-llm fast "Say hello in one word"
```

You should see a short greeting. If you see `LLM_CMD not set`, you have not created `config.env` (run `bin/init`). If you see a "command not found" error, the AI tool is not installed or not on your PATH.

## 3. Describe yourself in `profile.md`

Open it and replace each placeholder. Be specific; the AI scores every item against this text.

- **Field and topics:** list core topics, adjacent topics (scored lower) and out-of-scope ones.
- **Countries:** where you would go, and where you would not.
- **Must-haves:** funded position, language you can speak, start date.
- **What you have:** degree, grades, skills. This lets the AI judge "that you meet".

Do **not** put your phone number, address or email in it. The file is sent to your AI provider.

## 4. Choose your sources

Open `sources.txt`. One source per line:

```
rss  https://export.arxiv.org/rss/cs.AR         # a feed
page https://example-lab.org/open-positions     # a web page: new text becomes an item
```

Replace the arXiv line with a feed from your field (most arXiv categories have one). Add the "jobs" page of any lab you like.

## 5. First run

```bash
bin/daily
```

It fetches your sources, scores the new items, and builds `dashboard.html`. Open that file in your browser. Items are scored 0-10; low scores are hidden automatically.

Look at the raw list any time:

```bash
python3 scout/scout.py list new
python3 scout/scout.py set <id> shortlist     # or: ignore, applied, rejected
```

## 6. Run it every evening

On Mac or Linux, edit your schedule with `crontab -e` and add (use your real path):

```
0 19 * * * /Users/you/phd-hunt/bin/daily
```

For a desktop notification, set `NOTIFY_CMD` in `config.env`. Examples are inside the file.

## 7. Optional: build a checklist of research groups

This asks the AI to research every relevant group in your regions. It takes a while, uses many AI calls, and needs an AI with web access.

1. Edit `catalog/shards.txt`: one line per region (`id | role | scope`). Start with two or three lines, not all of them.
2. `bin/build-catalog` : the AI lists groups into `catalog.csv`.
3. `bin/verify-catalog` : a second pass checks each group still exists and who leads it.
4. `python3 catalog/select.py` : marks groups worth watching (`watch=yes`) using your rules.
5. `bin/find-openings` : looks for current openings in the watched groups.

`examples/catalog.sample.csv` shows what the result looks like. Treat every row as a lead to check, not as a fact.

## Troubleshooting

| Symptom | Fix |
|---|---|
| `LLM_CMD not set` | run `bin/init`, then edit `config.env` |
| `command not found: claude` (or your tool) | install it, or change `LLM_CMD` |
| `0 new` every day | your sources have nothing new, or `sources.txt` is empty/commented |
| Everything scores low | `profile.md` is too vague or too narrow |
| Dashboard looks empty | low scores are hidden; run `python3 scout/scout.py list new` to see everything |
| Many workers fail with rate-limit errors | lower the parallel limit (`i % 12`) in `bin/verify-catalog` and `bin/find-openings`, or use a paid plan |
| A site never gives results | it probably blocks scripts: use its email alerts instead |
| Cron job does nothing | use the full path to `bin/daily`; check `data/fetch-errors.log` |

## Updating

```bash
git pull
```

Your private files are not tracked, so a pull never overwrites them. New example files may appear in `examples/`.
