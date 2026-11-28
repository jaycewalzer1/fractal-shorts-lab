#!/bin/bash
# Render the new-format raw clips, one group per process, two at a time. Usage: ./run_v.sh G1 G2 ...
cd "$(dirname "$0")"; export NUMBA_NUM_THREADS=1 HQ=1
one(){ grep -q "GROUPDONE $1" out/v.log 2>/dev/null && return; python3 render/zoom.py $(cat specs/v/$1.group) >> out/v_$1.log 2>&1 && echo "GROUPDONE $1" >> out/v.log; }
gs=("$@"); for ((i=0;i<${#gs[@]};i+=2)); do one ${gs[i]} & [ -n "${gs[i+1]}" ] && one ${gs[i+1]} & wait; done
