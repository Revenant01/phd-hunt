# Customize it for your field

The project is built so you change **text files**, not code.

| I want to change | Edit | Notes |
|---|---|---|
| My field, topics, must-haves | `profile.md` | drives every score and the catalog prompts |
| Which AI and models | `config.env` | `LLM_CMD`, `MODEL_FAST/LONG/ALT` |
| Where to look for news | `sources.txt` | `rss`, `page`, `smartrecruiters` lines |
| Which regions the catalog covers | `catalog/shards.txt` | one line per region: `id \| role \| scope` |
| What counts as a top / good institution | `catalog/tiers.txt` | `<A\|B\|C> <regex>`; first match wins |
| People or groups I never want | `catalog/exclude.txt` | `<field> <regex>   # reason` |
| How strict "watch" is | `config.env` | `MIN_FIT` (1-5), `TIERS_OK` (e.g. `AB`) |
| Notifications | `config.env` | `NOTIFY_CMD`, text is in `$MSG` |

## Example: a biology student in Switzerland and Austria

`profile.md`: core topics single-cell genomics and bioinformatics; out of scope clinical trials.

`catalog/shards.txt` (one line per region):


```
ch  | long | Switzerland: ETH Zurich, EPFL, University of Basel, Zurich, Bern, Geneva, Lausanne; institutes SIB, FMI, EMBL-linked
at  | long | Austria: IST Austria, University of Vienna, Medical University of Vienna, Graz, IMP, IMBA
```

`catalog/tiers.txt` (replace the hardware examples with your own judgment):

```
A eth z|epfl|ist austria|embl
B basel|zurich|vienna|geneva|lausanne
```

`sources.txt`:

```
rss https://www.biorxiv.org/rss/subject/genomics.xml   # bioRxiv genomics
```

Then run `bin/build-catalog ch at`, `bin/verify-catalog`, `python3 catalog/select.py`.

## Writing a good profile

- Name topics the way job postings do, not the way a course does.
- Put deal-breakers in *Must-haves*; the scorer treats a violation as 0-3.
- Keep it under one page. Longer is not better.
- Update it when your interests change, then rerun `bin/daily`.

## Tuning the scoring

`bin/triage` holds the scoring prompt. The scale is 10 = open funded PhD in your field that you meet, 7-9 strong fit with a gap, 4-6 adjacent, 0-3 off-field or closed. If you want a different scale or extra rules, edit the prompt in that file. Always spot-check a few scores against the real posting.

## Different regions or languages

`catalog/prompt.txt` asks for ISO country codes and the group's own web page. Postings in other languages work, but add the local words for "open positions" to `catalog/openings-prompt.txt` (it already lists German, Dutch and English ones).

## Using other AI tools

Anything that reads a prompt on stdin and prints text works. Example for the `llm` CLI:

```
LLM_CMD='llm -m "$MODEL"'
```

A model without web access cannot build or verify the catalog, but it can still score daily items.
