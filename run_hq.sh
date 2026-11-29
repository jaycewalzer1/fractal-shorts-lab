#!/bin/bash
# Render the given ids at 1080x1920 (HQ), re-encode to out/hq/<id>.mp4, split into upload parts. Two workers.
# PY defaults to the project .venv if there is one; NUMBA_NUM_THREADS can be raised from the environment.
cd "$(dirname "$0")"; export NUMBA_NUM_THREADS=${NUMBA_NUM_THREADS:-1} HQ=1; mkdir -p out/hq out/chunks
PY=${PY:-$( [ -x .venv/bin/python ] && echo .venv/bin/python || echo python3 )}
one(){ $PY render/zoom.py specs/$1.json && cp out/$1.mp4 out/hq/$1.mp4 && render/chunk.sh $1 && cp out/$1.json rendered/ && echo "DONE $1"; }
ids=("$@"); ( for ((i=0;i<${#ids[@]};i+=2)); do one ${ids[i]}; done ) > out/hq_a.log 2>&1 &
( for ((i=1;i<${#ids[@]};i+=2)); do one ${ids[i]}; done ) > out/hq_b.log 2>&1 &
wait
