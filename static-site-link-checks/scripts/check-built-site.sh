#!/usr/bin/env bash
# Check every internal link and #fragment in a built static site, offline.
#
#   scripts/check-built-site.sh dist            # Astro, Starlight
#   scripts/check-built-site.sh out             # Next.js static export
#   scripts/check-built-site.sh public          # Hugo, Gatsby
#   scripts/check-built-site.sh _site           # Eleventy
#   scripts/check-built-site.sh build           # Docusaurus
#   scripts/check-built-site.sh out --fallback-extensions html   # extra lychee options go after the folder
#
# Exit code 0 = no broken internal links, 2 = broken links found (the list is printed).
# Needs lychee: https://lychee.cli.rs/guides/getting-started/
set -euo pipefail

DIR="${1:?Usage: check-built-site.sh <build output folder> [extra lychee options]}"
shift
HERE="$(cd "$(dirname "$0")/.." && pwd)"
ROOT="$(cd "$DIR" && pwd)" # --root-dir must be absolute

if ! command -v lychee >/dev/null 2>&1; then
  echo "lychee is not installed. See https://lychee.cli.rs/guides/getting-started/" >&2
  exit 127
fi

lychee --config "$HERE/lychee.toml" --root-dir "$ROOT" "$@" "$DIR/**/*.html"
