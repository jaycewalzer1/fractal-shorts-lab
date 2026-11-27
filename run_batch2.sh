#!/bin/bash
cd "$(dirname "$0")"; export NUMBA_NUM_THREADS=1
( for v in y301 y302 y303 y305 y304; do python3 render/zoom.py specs/$v.json; done ) > out/b1.log 2>&1 &
( for v in y307 y308 y306; do python3 render/zoom.py specs/$v.json; done ) > out/b2.log 2>&1 &
wait
