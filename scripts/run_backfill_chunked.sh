#!/usr/bin/env bash

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

FROM_DATE="${1:-2007-01-01}"
TO_DATE="${2:-2026-03-29}"
CHUNK_DAYS="${CHUNK_DAYS:-90}"
MAX_RETRIES_PER_STEP="${MAX_RETRIES_PER_STEP:-2}"
CHECKPOINT_FILE="state/backfill_checkpoint.json"
LOG_DIR="state/backfill_chunks"

mkdir -p "$LOG_DIR"

py_date() {
  python3 - "$@" <<'PY'
from datetime import date, timedelta
import sys

op = sys.argv[1]
if op == "add":
    base = date.fromisoformat(sys.argv[2])
    delta = int(sys.argv[3])
    print((base + timedelta(days=delta)).isoformat())
elif op == "min":
    left = date.fromisoformat(sys.argv[2])
    right = date.fromisoformat(sys.argv[3])
    print(left.isoformat() if left <= right else right.isoformat())
elif op == "gt":
    left = date.fromisoformat(sys.argv[2])
    right = date.fromisoformat(sys.argv[3])
    print("1" if left > right else "0")
else:
    raise SystemExit(f"unsupported op: {op}")
PY
}

checkpoint_last_completed() {
  if [[ ! -f "$CHECKPOINT_FILE" ]]; then
    return 1
  fi
  python3 - "$CHECKPOINT_FILE" <<'PY'
import json
import sys
from pathlib import Path

path = Path(sys.argv[1])
data = json.loads(path.read_text())
value = data.get("last_completed_date")
if not isinstance(value, str):
    raise SystemExit(1)
print(value)
PY
}

current_start="$FROM_DATE"
if checkpoint_value="$(checkpoint_last_completed 2>/dev/null)"; then
  if [[ "$(py_date gt "$checkpoint_value" "$FROM_DATE")" == "1" ]] || [[ "$checkpoint_value" == "$FROM_DATE" ]]; then
    current_start="$(py_date add "$checkpoint_value" 1)"
  fi
fi

echo "Chunked backfill runner"
echo "  Root: $ROOT_DIR"
echo "  From: $FROM_DATE"
echo "  To:   $TO_DATE"
echo "  Starting from: $current_start"
echo "  Chunk days: $CHUNK_DAYS"
echo "  Logs: $LOG_DIR"

while [[ "$(py_date gt "$current_start" "$TO_DATE")" != "1" ]]; do
  chunk_end="$(py_date add "$current_start" "$((CHUNK_DAYS - 1))")"
  chunk_end="$(py_date min "$chunk_end" "$TO_DATE")"
  chunk_log="$LOG_DIR/${current_start}_to_${chunk_end}.log"

  echo "[$(date '+%Y-%m-%d %H:%M:%S')] chunk start $current_start -> $chunk_end"

  attempt=1
  advanced=0
  while [[ "$attempt" -le "$MAX_RETRIES_PER_STEP" ]]; do
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] attempt $attempt: uv run navall backfill --from $current_start --to $chunk_end" | tee -a "$chunk_log"
    if uv run navall backfill --from "$current_start" --to "$chunk_end" >>"$chunk_log" 2>&1; then
      if checkpoint_value="$(checkpoint_last_completed 2>/dev/null)"; then
        next_start="$(py_date add "$checkpoint_value" 1)"
      else
        next_start="$(py_date add "$chunk_end" 1)"
      fi
      echo "[$(date '+%Y-%m-%d %H:%M:%S')] chunk complete at checkpoint $checkpoint_value" | tee -a "$chunk_log"
      current_start="$next_start"
      advanced=1
      break
    fi

    checkpoint_after=""
    if checkpoint_after="$(checkpoint_last_completed 2>/dev/null)"; then
      if [[ "$(py_date gt "$checkpoint_after" "$current_start")" == "1" ]] || [[ "$checkpoint_after" == "$current_start" ]]; then
        next_start="$(py_date add "$checkpoint_after" 1)"
        echo "[$(date '+%Y-%m-%d %H:%M:%S')] partial progress detected through $checkpoint_after" | tee -a "$chunk_log"
        current_start="$next_start"
        advanced=1
        break
      fi
    fi

    echo "[$(date '+%Y-%m-%d %H:%M:%S')] chunk attempt $attempt failed without checkpoint progress" | tee -a "$chunk_log"
    attempt="$((attempt + 1))"
    sleep 5
  done

  if [[ "$advanced" -ne 1 ]]; then
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] stopping after repeated failure for $current_start -> $chunk_end" >&2
    exit 1
  fi
done

echo "[$(date '+%Y-%m-%d %H:%M:%S')] chunked backfill complete through $TO_DATE"
