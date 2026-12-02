#!/bin/bash
# Download every non-empty pack of a list_packs.py listing, one at a time, resuming partial files.
# Usage: fetch_packs.sh <listing.tsv> <zip dir>. A pack counts as done when its size on disk
# equals the listed Content-Length. Run on 2026-12-01 to 02 with the listing in
# notes/sweeps/_evidence/replay_packs_4.9.2_2026-12-01.tsv and ~/replays/4.9.2/_zips.
# The listing is read and filtered in this process into a variable (nothing is written over it, so
# it may live in the zip dir, even as packs.tsv); a missing or unreadable listing, a failed filter
# or an empty result refuses with exit 1. http:// URLs on Blizzard's Akamai host are fetched over
# https, and curl may only use https. Exits 1 if any pack is incomplete, after the final counts.
set -u
set -o pipefail
[ -r "${1:-}" ] || { echo "cannot read listing: ${1:-}"; exit 1; }
listing=$(realpath "$1"); mkdir -p "$2"; cd "$2" || exit 1
filtered=$(tr -d '\r' < "$listing" | awk -F'\t' '$3>=1000{print $3"\t"$4}' \
  | sed 's#^\([0-9]*\t\)http://blzdistsc2-a\.akamaihd\.net/#\1https://blzdistsc2-a.akamaihd.net/#') \
  || { echo "cannot filter listing $listing"; exit 1; }
[ -n "$filtered" ] || { echo "no packs of at least 1000 bytes in $listing"; exit 1; }
n=0; ok=0; bad=0
while IFS=$'\t' read -r size url; do
  n=$((n+1)); f=$(basename "$url")
  have=$(stat -c %s "$f" 2>/dev/null || echo 0)
  if [ "$have" != "$size" ]; then
    curl -fsSL --proto =https --proto-redir =https --retry 5 --retry-delay 5 -C - -o "$f" "$url"
  fi
  have=$(stat -c %s "$f" 2>/dev/null || echo 0)
  if [ "$have" = "$size" ]; then ok=$((ok+1)); else bad=$((bad+1)); echo "BAD $f have=$have want=$size"; fi
  echo "$(date +%H:%M:%S) $n done ok=$ok bad=$bad" > progress.txt
done <<< "$filtered"
echo "FINISHED packs=$n ok=$ok bad=$bad total_bytes=$(du -sb . | cut -f1)"
[ "$bad" -eq 0 ] || exit 1
