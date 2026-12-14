#!/bin/bash
# xsim of demod.sv against demod_model.py (about a minute).
#   sim_demod.sh [HLOG] [COUNT] [J0]     (defaults 8 3000 5)
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
hlog=${1:-8}; count=${2:-3000}; j0=${3:-5}
out=$here/build/sim_demod
vec=$out/vec-$hlog-$count-$j0
mkdir -p "$out" && cd "$out"
env -u LD_LIBRARY_PATH -u PYTHONHOME -u PYTHONPATH /usr/bin/python3 "$here/demod_model.py" vectors "$vec" 1000000 "$count" "$hlog" "$j0"
cp "$vec/table.hex" table.hex
export LD_LIBRARY_PATH=$here/build/compat:${LD_LIBRARY_PATH:-}
xvlog -sv "$here/demod.sv" "$here/tb_demod.sv" > xvlog.log
xelab -debug off tb_demod -generic_top "HLOG=$hlog" -generic_top "COUNT=$count" -s tb_demod > xelab.log
xsim tb_demod -R -testplusarg "dir=$vec" > xsim.log
grep -E "demod:|PASS|FAIL|ERROR|Fatal" xsim.log | head -20
