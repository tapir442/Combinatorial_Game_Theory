#!/bin/bash
# xsim of the whole split check (check_top + check_ddr) with core and MIG models.
#   sim_check_full.sh [NS] [LIM] [LOAD] [PRE] [N0] [HEAPS]   (defaults 4 4096 20627 65536 1000000 512)
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
ns=${1:-4}; lim=${2:-4096}; load=${3:-20627}; pre=${4:-65536}; n0=${5:-1000000}; heaps=${6:-512}
out=$here/build/sim_check_full
mkdir -p "$out" && cd "$out"
vec=$here/build/sim_check_cluster/vec-$n0-$heaps
if [ ! -f "$vec/expect.txt" ]; then
    env -u LD_LIBRARY_PATH -u PYTHONHOME -u PYTHONPATH /usr/bin/python3 "$here/gen_check_vectors.py" "$vec" "$n0" "$heaps"
fi
export LD_LIBRARY_PATH=$here/build/compat:${LD_LIBRARY_PATH:-}
xpm=$XILINX_VIVADO/data/ip/xpm
xvlog -sv "$xpm/xpm_cdc/hdl/xpm_cdc.sv" "$xpm/xpm_memory/hdl/xpm_memory.sv" "$xpm/xpm_fifo/hdl/xpm_fifo.sv" \
      "$here/check_pkg.sv" "$here/check_group_lr.sv" "$here/check_stream.sv" "$here/check_cluster.sv" \
      "$here/check_top.sv" "$here/check_deep.sv" "$here/check_ddr.sv" "$here/tb_check_full.sv" > xvlog.log
xvlog "$XILINX_VIVADO/data/verilog/src/glbl.v" >> xvlog.log
xelab -debug off tb_check_full glbl -generic_top "NS=$ns" -generic_top "LIM=$lim" -generic_top "LOAD=$load" \
      -generic_top "PRE=$pre" -generic_top "NMAX=$((n0 + heaps))" -generic_top "HMAX=$heaps" \
      -s tb_check_full > xelab.log
xsim tb_check_full -R -testplusarg "dir=$vec" > xsim.log
grep -E "full:|PASS|FAIL|ERROR|Fatal|unresolved:" xsim.log | head -100
