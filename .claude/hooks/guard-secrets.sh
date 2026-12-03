#!/bin/bash
# PreToolUse: block tool calls that would read API keys, config.env or dotenv files.
input=$(cat)
if printf '%s' "$input" | grep -qE 'api[-_]?key|config\.env|(^|[/" ])\.env([." ]|$)'; then
  echo "Blocked: this would read a secret (API key / env file)." >&2
  exit 2
fi
exit 0
