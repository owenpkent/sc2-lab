#!/bin/bash
# Unpack every pack into one flat directory, 4 packs at a time, never overwriting; record each
# pack's member list in <root>/members/<pack>.txt (the indexer maps replays to packs from it).
# Usage: unpack_packs.sh <root> [unzip binary]. Packs are read from <root>/_zips.
# The password is the one Blizzard publishes for its replay archives (s2client-proto README).
# Each pack is extracted into a staging dir <root>/staging/<pack> and its members are moved into
# <root>/replays only after extraction succeeded, so an interrupted run never leaves a truncated
# replay behind. A member whose name already exists in replays/ must be byte-identical (cmp), else
# the pack FAILs. Exits 1 if any pack failed, after printing the final counts.
set -u
ROOT=$(realpath "$1"); U=${2:-unzip}
mkdir -p "$ROOT/replays" "$ROOT/members" "$ROOT/staging"; cd "$ROOT/_zips" || exit 1
one() {
  z="$1"; b="${z%.zip}"; st="$ROOT/staging/$b"
  [ -f "$ROOT/members/$b.done" ] && return 0
  rm -rf "$st"; mkdir -p "$st"
  "$U" -Z1 "$z" > "$ROOT/members/$b.txt" || { echo "FAIL $b"; rm -rf "$st"; return 1; }
  if ! nice -n 10 "$U" -q -P iagreetotheeula "$z" -d "$st"; then
    echo "FAIL $b"; rm -rf "$st"; return 1
  fi
  # every listed member must be in the staging dir, then move; clashes must be identical
  while IFS= read -r m; do
    case "$m" in */) continue;; esac
    if [ ! -f "$st/$m" ]; then echo "FAIL $b missing $m"; rm -rf "$st"; return 1; fi
    if [ -e "$ROOT/replays/$m" ] && ! cmp -s "$st/$m" "$ROOT/replays/$m"; then
      echo "FAIL $b differs from existing $m"; rm -rf "$st"; return 1
    fi
  done < "$ROOT/members/$b.txt"
  while IFS= read -r m; do
    case "$m" in */) continue;; esac
    [ -e "$ROOT/replays/$m" ] || { mkdir -p "$(dirname "$ROOT/replays/$m")"; mv "$st/$m" "$ROOT/replays/$m"; }
  done < "$ROOT/members/$b.txt"
  rm -rf "$st"
  touch "$ROOT/members/$b.done"; echo "ok $b $(wc -l < "$ROOT/members/$b.txt")"
}
export -f one; export U ROOT
find . -maxdepth 1 -name '*.zip' -printf '%f\0' | sort -z | xargs -0 -P 4 -n 1 bash -c 'one "$1"' _
rc=$?
echo "UNPACKED packs_done=$(ls "$ROOT"/members/*.done 2>/dev/null | wc -l) files=$(ls "$ROOT/replays" | wc -l)" \
  "bytes=$(du -sb "$ROOT/replays" | cut -f1)"
[ "$rc" -eq 0 ] || exit 1
