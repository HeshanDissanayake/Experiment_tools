#!/usr/bin/env bash
set -euo pipefail

command -v jq >/dev/null || {
    echo "Error: jq is required" >&2
    exit 1
}

jq -c '.configs[]' | while read -r obj; do
    path=$(jq -r '
        to_entries
        | map("\(.key)/\(.value)")
        | join("/")
    ' <<< "$obj")

    echo "Creating $path"
    mkdir -p "$path"
done
