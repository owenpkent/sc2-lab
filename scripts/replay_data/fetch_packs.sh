#!/bin/bash
# Download every non-empty pack of a list_packs.py listing, one at a time, resuming partial files.
# Usage: fetch_packs.sh <listing.tsv> <zip dir>. A pack counts as done when its size on disk
# equals the listed Content-Length. Run on 2026-12-01 to 02 with the listing in
# notes/sweeps/_evidence/replay_packs_4.9.2_2026-12-01.tsv and ~/replays/4.9.2/_zips.
set -u
listing=$(realpath "$1"); mkdir -p "$2"; cd "$2" || exit 1
awk -F'\t' '$3>=1000{print $3"\t"$4}' "$listing" | tr -d '\r' > packs.tsv
n=0; ok=0; bad=0
while IFS=$'\t' read -r size url; do
  n=$((n+1)); f=$(basename "$url")
  have=$(stat -c %s "$f" 2>/dev/null || echo 0)
  if [ "$have" != "$size" ]; then curl -fsSL --retry 5 --retry-delay 5 -C - -o "$f" "$url"; fi
  have=$(stat -c %s "$f" 2>/dev/null || echo 0)
  if [ "$have" = "$size" ]; then ok=$((ok+1)); else bad=$((bad+1)); echo "BAD $f have=$have want=$size"; fi
  echo "$(date +%H:%M:%S) $n done ok=$ok bad=$bad" > progress.txt
done < packs.tsv
echo "FINISHED packs=$n ok=$ok bad=$bad total_bytes=$(du -sb . | cut -f1)"
