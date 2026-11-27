#!/bin/bash
# two workers, one core each
cd "$(dirname "$0")"
export NUMBA_NUM_THREADS=1
( python3 render/zoom.py specs/z101.json specs/z102.json specs/z103.json; python3 render/zoom.py specs/z106.json specs/z107.json; python3 render/zoom.py specs/z110.json ) > out/w1.log 2>&1 &
( python3 render/zoom.py specs/z104.json specs/z105.json; python3 render/zoom.py specs/z108.json specs/z109.json; python3 render/zoom.py specs/z111.json ) > out/w2.log 2>&1 &
wait
