#!/usr/bin/env bash
set -euo pipefail

ROOT="${1:-.}"

# Safety check
if [[ ! -d "$ROOT" ]]; then
    echo "Error: '$ROOT' is not a directory" >&2
    exit 1
fi

echo "Removing empty directories under: $ROOT"

# -depth ensures bottom-up deletion
find "$ROOT" -type d -empty -depth -print -delete
