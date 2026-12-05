#!/bin/bash
# Unpack every pack into one flat directory, 4 packs at a time, never overwriting; record each
# pack's member list in <root>/members/<pack>.txt (the indexer maps replays to packs from it).
# Usage: unpack_packs.sh <root> [unzip binary]. Packs are read from <root>/_zips.
# The password is the one Blizzard publishes for its replay archives (s2client-proto README).
# Each pack is extracted into a staging dir <root>/staging/<pack>; its members are then published
# into <root>/replays without overwriting (hard link, atomic), so an interrupted run never leaves
# a truncated replay behind. If a name already exists (another pack, or a racing worker), the
# existing file must be byte-identical (cmp), else the pack FAILs. Any failed mkdir, link or marker
# write FAILs the pack (no marker). Exits 1 if any pack failed, after printing the final counts.
# Markers: <pack>.done2 (content v2) means verified. A legacy <pack>.done from the earlier
# unpacker (unzip -n, no staging) is not trusted: the pack's installed members are checked against
# the zip's central directory (size and CRC32, no re-extraction), then .done2 is written, or FAIL.
set -u
ROOT=$(realpath "$1"); U=${2:-unzip}
mkdir -p "$ROOT/replays" "$ROOT/members" "$ROOT/staging"; cd "$ROOT/_zips" || exit 1
# usage: python3 -I -c "$VALIDATE" <zip> <replays dir> <member list>; exit 1 on any missing or
# mismatched member, else rewrite the member list from the zip's central directory
VALIDATE='
import os, sys, zipfile, zlib
bad = 0
for i in zipfile.ZipFile(sys.argv[1]).infolist():
    if i.is_dir():
        continue
    p = os.path.join(sys.argv[2], i.filename)
    if not os.path.isfile(p) or os.path.getsize(p) != i.file_size:
        print("mismatch (missing or size)", i.filename); bad += 1; continue
    crc = 0
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            crc = zlib.crc32(chunk, crc)
    if crc != i.CRC:
        print("mismatch (crc)", i.filename); bad += 1
if bad:
    sys.exit(1)
# the legacy member list may be incomplete: rebuild it from the same central directory
import tempfile
fd, tmp = tempfile.mkstemp(prefix=os.path.basename(sys.argv[3]) + ".", suffix=".partial",
                           dir=os.path.dirname(os.path.abspath(sys.argv[3])))
try:
    with os.fdopen(fd, "w", encoding="utf-8", newline=chr(10)) as f:
        f.writelines(i.filename + chr(10) for i in zipfile.ZipFile(sys.argv[1]).infolist())
    os.replace(tmp, sys.argv[3])
finally:
    if os.path.exists(tmp):
        os.unlink(tmp)
'
one() {
  z="$1"; b="${z%.zip}"; st="$ROOT/staging/$b"
  [ -f "$ROOT/members/$b.done2" ] && return 0
  if [ -f "$ROOT/members/$b.done" ]; then  # legacy marker: validate, do not re-extract
    if python3 -I -c "$VALIDATE" "$z" "$ROOT/replays" "$ROOT/members/$b.txt" \
       && echo v2 > "$ROOT/members/$b.done2"; then
      echo "ok $b (legacy marker validated)"; return 0
    fi
    echo "FAIL $b legacy marker, installed members do not match the zip"; return 1
  fi
  fail() { echo "FAIL $b $*"; rm -rf "$st"; return 1; }
  rm -rf "$st"; mkdir -p "$st" || { echo "FAIL $b staging"; return 1; }
  "$U" -Z1 "$z" > "$ROOT/members/$b.txt" || { fail "listing"; return 1; }
  [ -s "$ROOT/members/$b.txt" ] || { fail "empty listing"; return 1; }
  nice -n 10 "$U" -q -P iagreetotheeula "$z" -d "$st" || { fail "extraction"; return 1; }
  while IFS= read -r m; do
    case "$m" in */) continue;; esac
    [ -f "$st/$m" ] || { fail "missing $m"; return 1; }
    mkdir -p "$(dirname "$ROOT/replays/$m")" || { fail "mkdir for $m"; return 1; }
    # -T: the destination is the exact file name, never a directory to link into
    if ! ln -T "$st/$m" "$ROOT/replays/$m" 2>/dev/null; then  # exists, or the link itself failed
      if [ -f "$ROOT/replays/$m" ] && cmp -s "$st/$m" "$ROOT/replays/$m"; then :
      else fail "cannot publish $m (differs from existing file or link failed)"; return 1; fi
    fi
  done < "$ROOT/members/$b.txt"
  rm -rf "$st"
  echo v2 > "$ROOT/members/$b.done2" || { echo "FAIL $b marker"; return 1; }
  echo "ok $b $(wc -l < "$ROOT/members/$b.txt")"
}
export -f one; export U ROOT VALIDATE
find . -maxdepth 1 -name '*.zip' -printf '%f\0' | sort -z | xargs -0 -P 4 -n 1 bash -c 'one "$1"' _
rc=$?
echo "UNPACKED packs_done=$(ls "$ROOT"/members/*.done2 2>/dev/null | wc -l) files=$(ls "$ROOT/replays" | wc -l)" \
  "bytes=$(du -sb "$ROOT/replays" | cut -f1)"
[ "$rc" -eq 0 ] || exit 1
