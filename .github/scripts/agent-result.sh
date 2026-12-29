#!/usr/bin/env bash
# Print the final message of a Claude Code run.
# Usage: agent-result.sh <execution file> <heading the message should start with>
set -euo pipefail

# Text before the heading is dropped. GitHub limits comments to 65536 characters.
result=$(jq -r --arg heading "$2" '
  [.[] | select(.type == "result")] | last | .result // ""
  | split($heading)
  | if length > 1 then $heading + (.[1:] | join($heading)) else (.[0] // "") end
  | .[0:60000]' "$1")

if [[ ! "$result" =~ [^[:space:]] ]]; then
  echo "::error::The agent returned no result." >&2
  exit 1
fi
printf '%s\n' "$result"
