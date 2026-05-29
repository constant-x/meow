#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SOURCE_INBOX="${1:-$ROOT_DIR/inbox}"
RUN_DIR="$ROOT_DIR/work/demo_run"
DEMO_INBOX="$RUN_DIR/inbox"
OUTBOX="${2:-$RUN_DIR/sorted_mail}"

if [[ ! -d "$SOURCE_INBOX" ]]; then
  echo "ERROR: inbox directory not found: $SOURCE_INBOX" >&2
  exit 1
fi

rm -rf "$RUN_DIR"
mkdir -p "$DEMO_INBOX"
cp -R "$SOURCE_INBOX"/. "$DEMO_INBOX"/

echo "Processing copy of inbox: $DEMO_INBOX"
echo "Output directory: $OUTBOX"

PYTHONPATH="$ROOT_DIR/src" python3 -m mail_sorter \
  --inbox "$DEMO_INBOX" \
  --outbox "$OUTBOX" \
  --config "$ROOT_DIR/config/categories.json" \
  --mode move | tee "$RUN_DIR/run.log"

remaining="$(find "$DEMO_INBOX" -maxdepth 1 -type f | wc -l | tr -d ' ')"
if [[ "$remaining" != "0" ]]; then
  echo "ERROR: $remaining files stayed in demo inbox" >&2
  exit 1
fi

echo "OK: all files from the demo inbox were moved into category folders."
echo "Open the HTML report: $OUTBOX/_reports/summary.html"
