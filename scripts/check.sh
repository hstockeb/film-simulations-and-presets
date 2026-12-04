#!/usr/bin/env bash
# Validate every preset in presets/.
#
# The checks themselves live in check.py, which parses the XMP rather than
# grepping it: every preset embeds a nested <crs:Look> block that repeats
# several of the same element and attribute names, and text matching cannot
# tell the two apart. See that file for the full list of checks.
#
# Exit 0 if all pass, 1 if any preset fails, 2 if the run could not happen.

set -euo pipefail

cd "$(dirname "$0")/.."

if ! command -v python3 >/dev/null 2>&1; then
  echo "check.sh: python3 is required but was not found on PATH" >&2
  exit 2
fi

# Belt-and-braces: xmllint is stricter than ElementTree about some malformed
# XMP, so run it first when it is available. It is optional, not required.
if command -v xmllint >/dev/null 2>&1; then
  find presets -name '*.xmp' -print0 |
    while IFS= read -r -d '' f; do
      xmllint --noout "$f" || { echo "check.sh: malformed XML: $f" >&2; exit 1; }
    done
fi

exec python3 scripts/check.py "$@"
