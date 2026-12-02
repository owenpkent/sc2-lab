#!/bin/bash
# Unpack every pack into one flat directory, 4 packs at a time, never overwriting; record each
# pack's member list in <root>/members/<pack>.txt (the indexer maps replays to packs from it).
# Usage: unpack_packs.sh <root> [unzip binary]. Packs are read from <root>/_zips.
# The password is the one Blizzard publishes for its replay archives (s2client-proto README).
set -u
ROOT=$(realpath "$1"); U=${2:-unzip}
mkdir -p "$ROOT/replays" "$ROOT/members"; cd "$ROOT/_zips" || exit 1
one() {
  z="$1"; b="${z%.zip}"
  [ -f "$ROOT/members/$b.done" ] && return 0
  "$U" -Z1 "$z" > "$ROOT/members/$b.txt"
  if nice -n 10 "$U" -q -n -P iagreetotheeula "$z" -d "$ROOT/replays"; then
    touch "$ROOT/members/$b.done"; echo "ok $b $(wc -l < "$ROOT/members/$b.txt")"
  else echo "FAIL $b"; fi
}
export -f one; export U ROOT
ls *.zip | xargs -P 4 -I{} bash -c "one {}"
echo "UNPACKED packs_done=$(ls "$ROOT"/members/*.done | wc -l) files=$(ls "$ROOT/replays" | wc -l)" \
  "bytes=$(du -sb "$ROOT/replays" | cut -f1)"
