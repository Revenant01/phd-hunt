---
name: delegate
description: Hand bulk reading, extraction, summarising or first-pass scoring to the cheap LLM configured in config.env instead of spending your main model's tokens. Use before reading any long page, PDF, feed dump, email batch or listing set.
---

# Delegate to workers

```bash
bin/ask-llm <fast|long|alt> "<prompt>" [file ...]
```

Workers see only the prompt and attached files. Save web content to `data/` first, then attach it.

| Task | Role |
|------|------|
| Extract fields from a listing, parse HTML/email | fast |
| Long docs, many listings, scoring vs `profile.md`, web research | long |
| Result looks wrong / cross-check | alt |

Ask for a fixed format (JSON or CSV), "only facts present in the input; `unknown` otherwise", a source link per claim; batch many items per call. Spot-check one or two items against the source before trusting a batch.
