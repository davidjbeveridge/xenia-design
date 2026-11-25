#!/usr/bin/env bash
# Use an isolated headless Chrome profile; no other open browser is touched.
set -euo pipefail
cd "$(dirname "$0")"
chrome="${CHROME_BIN:-/Applications/Google Chrome.app/Contents/MacOS/Google Chrome}"
profile="$(mktemp -d)"
trap 'rm -rf "$profile"' EXIT
for key in review-a review-b stop-a stop-b; do
  rm -f "$key.png"
  "$chrome" --headless --user-data-dir="$profile" --disable-background-networking --no-first-run --force-device-scale-factor=1 --hide-scrollbars --window-size=1200,800 --screenshot="$PWD/$key.png" "file://$PWD/compare.html#$key" >/dev/null
  test -s "$key.png"
done
