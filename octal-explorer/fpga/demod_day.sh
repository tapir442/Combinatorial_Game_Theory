#!/bin/bash
# One bounded long-run session with the demodulation on (2026-12-11, user: "run it once"):
# continues the main run from its state file, ~1 day (2.16e12 values), records to
# build/demod/demod-<n0>.bin here; then switches the demodulation off and hands the board
# back to the normal service (officers-board, no demodulation).
W=$(cd "$(dirname "$0")" && pwd)
M=/home/tapir/research-disk/Combinatorial_Game_Theory/octal-explorer/fpga
P=/dev/serial/by-id/usb-Digilent_Digilent_USB_Device_210292BF7051-if01-port0
log=$M/build/board-run.log
trap '' INT                     # SIGINT goes to run_board.py: it finishes the block and saves
echo "$(date '+%F %T') demodulation day: starting run_board.py (fpga-demod worktree)" | tee -a "$log"
(trap - INT; exec python3 -u "$W/run_board.py" --port "$P" --no-check --demod --total 2.16e12 --state "$M/build/board-state.bin") 2>&1 | tee -a "$log"
rc=${PIPESTATUS[0]}
python3 - "$W" "$P" <<'PY'
import importlib.util, os, sys, termios, time
spec = importlib.util.spec_from_file_location("rb", os.path.join(sys.argv[1], "run_board.py"))
rb = importlib.util.module_from_spec(spec); spec.loader.exec_module(rb)
fd = rb.open_port(sys.argv[2]); time.sleep(0.5); termios.tcflush(fd, termios.TCIOFLUSH)
rb.demod_off(fd)
PY
echo "$(date '+%F %T') demodulation day: run_board.py exit $rc, demodulation off; starting officers-board" | tee -a "$log"
systemctl --user start officers-board
