#!/bin/bash
# Clone fractal engines into engines/<name>/ (ignored by git: they are other people's repos, not ours).
#   engines/get.sh                 # list them and say which are here
#   engines/get.sh fractalshades   # clone one (shallow)
#   engines/get.sh all             # clone all eight (several GB: rff_super alone is about 1.1 GB)
# The list is engines/engines.txt. Clones are the upstream's current head; the commit read on 2026-12-06 is in the list.
set -e
cd "$(dirname "$0")"
list() { grep -v '^#' engines.txt | awk 'NF>=2{print $1" "$2}'; }
if [ -z "$1" ]; then
  list | while read n r; do [ -d "$n/.git" ] && echo "here     $n  ($r)" || echo "missing  $n  ($r)"; done; exit 0
fi
[ "$1" = all ] && pick=$(list | awk '{print $1}') || pick="$@"
for n in $pick; do
  r=$(list | awk -v n="$n" '$1==n{print $2}')
  [ -z "$r" ] && { echo "unknown engine: $n"; exit 1; }
  [ -d "$n/.git" ] || GIT_LFS_SKIP_SMUDGE=1 git clone -q --depth 1 "https://github.com/$r" "$n"
  echo "ok engines/$n at $(git -C "$n" log -1 --format=%h)"
done
