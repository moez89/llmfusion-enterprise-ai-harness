#!/usr/bin/env bash
# Run a Lighthouse audit against a URL and save HTML + JSON reports.
# Usage: ./lighthouse.sh [URL]   (default: http://localhost:4173/)
set -euo pipefail

URL="${1:-http://localhost:4173/}"
OUT_DIR="$(dirname "$0")/reports"
mkdir -p "$OUT_DIR"
STAMP="$(date +%Y%m%d-%H%M%S)"
BASE="$OUT_DIR/lh-$STAMP"

if ! command -v lighthouse >/dev/null 2>&1 && ! npx --no-install lighthouse --version >/dev/null 2>&1; then
  echo "Lighthouse not found. Install with: npm i -g lighthouse (needs Chrome)." >&2
  exit 1
fi

RUN="lighthouse"
command -v lighthouse >/dev/null 2>&1 || RUN="npx lighthouse"

echo "Auditing $URL ..."
$RUN "$URL" \
  --quiet \
  --chrome-flags="--headless=new --no-sandbox" \
  --preset=desktop \
  --only-categories=performance \
  --output=html --output=json \
  --output-path="$BASE"

echo "Reports written to:"
echo "  $BASE.report.html"
echo "  $BASE.report.json"
echo
echo "Key metrics:"
node -e '
  const fs = require("fs");
  const p = process.argv[1] + ".report.json";
  const r = JSON.parse(fs.readFileSync(p, "utf8"));
  const a = r.audits;
  const f = (k) => a[k] ? a[k].displayValue : "n/a";
  console.log("  Performance score :", Math.round((r.categories.performance.score||0)*100));
  console.log("  LCP               :", f("largest-contentful-paint"));
  console.log("  TBT (INP proxy)   :", f("total-blocking-time"));
  console.log("  CLS               :", f("cumulative-layout-shift"));
  console.log("  TTFB              :", f("server-response-time"));
' "$BASE" || true
