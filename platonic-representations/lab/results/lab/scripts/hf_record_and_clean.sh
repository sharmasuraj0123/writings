#!/bin/bash
# usage: hf_record_and_clean.sh <repo_id> [clean]
# Appends "<repo_id> <resolved main sha> <bytes>" to out/model_revisions.tsv, and with 'clean'
# deletes that repo's cached weight blobs (snapshot symlink targets) and its model dir.
set -e
repo="$1"; d="$HOME/.cache/huggingface/hub/models--${repo//\//--}"
[ -d "$d" ] || { echo "no cache dir for $repo"; exit 1; }
sha=$(cat "$d/refs/main")
bytes=$(find -L "$d/snapshots" -type f -printf '%s\n' | awk '{s+=$1} END {print s}')
grep -q "^$repo	" "$HOME/prh-ref/lab/results/lab/out/model_revisions.tsv" 2>/dev/null || \
  printf '%s\t%s\t%s\n' "$repo" "$sha" "$bytes" >> "$HOME/prh-ref/lab/results/lab/out/model_revisions.tsv"
if [ "$2" = "clean" ]; then
  find "$d/snapshots" -type l | while read -r l; do t=$(readlink -f "$l"); [ -f "$t" ] && rm -f "$t"; done
  rm -rf "$d"; echo "cleaned $repo"
fi
