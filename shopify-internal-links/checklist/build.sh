#!/bin/sh
# Renders the checklist HTML to PDF with headless Chrome (fonts load from Google Fonts, so stay online).
# macOS path below; on Linux use google-chrome or chromium instead.
set -e
cd "$(dirname "$0")"
CHROME="${CHROME:-/Applications/Google Chrome.app/Contents/MacOS/Google Chrome}"
"$CHROME" --headless=new --disable-gpu --no-pdf-header-footer --virtual-time-budget=8000 \
  --print-to-pdf="shopify-internal-links-checklist.pdf" "file://$(pwd)/shopify-internal-links-checklist.html"
echo "Wrote shopify-internal-links-checklist.pdf"
