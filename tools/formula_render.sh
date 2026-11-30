#!/bin/bash
# Render formula-arm specs at 1080x1920, one zoom.py call per target so both videos on a target share keyframes,
# then copy to out/hq and split into upload parts. Usage: tools/formula_render.sh "opt01 opt16" "opt02 opt15" ...
cd "$(dirname "$0")/.."; export HQ=1; mkdir -p out/hq out/chunks
PY=${PY:-$( [ -x .venv/bin/python ] && echo .venv/bin/python || echo python3 )}
for grp in "$@"; do
  $PY render/zoom.py $(for i in $grp; do echo specs/$i.json; done) || { echo "FAILED $grp"; continue; }
  for i in $grp; do cp out/$i.mp4 out/hq/$i.mp4 && render/chunk.sh $i && cp out/$i.json rendered/ && echo "DONE $i"; done
done
