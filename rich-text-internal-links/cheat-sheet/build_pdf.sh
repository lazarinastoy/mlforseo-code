#!/usr/bin/env bash
# Rebuild the PDF cheat sheet from cheat-sheet.html with headless Chrome.
# Usage: bash cheat-sheet/build_pdf.sh   (from the rich-text-internal-links folder)
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
CHROME="${CHROME:-}"
for c in "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" "$(command -v google-chrome || true)" "$(command -v chromium || true)"; do
  if [ -z "$CHROME" ] && [ -n "$c" ] && [ -x "$c" ]; then CHROME="$c"; fi
done
[ -n "$CHROME" ] || { echo "Chrome not found: set CHROME=/path/to/chrome"; exit 1; }
"$CHROME" --headless=new --disable-gpu --no-pdf-header-footer --virtual-time-budget=5000 \
  --print-to-pdf="$HERE/../rich-text-internal-links-cheat-sheet.pdf" "file://$HERE/cheat-sheet.html"
echo "Wrote rich-text-internal-links-cheat-sheet.pdf"
