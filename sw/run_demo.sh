#!/usr/bin/env bash
# Homer: the systolic demo. From the repo root: ./sw/run_demo.sh   Output: logs/demo/ (demo.log, fir.svg, band.svg)
# Makes the stimulus (sw/demo/demo.py gen), runs sa_linear and sa_hex under Verilator, and checks the pins against NumPy.
set -uo pipefail
cd "$(git rev-parse --show-toplevel)"
mkdir -p logs/demo build/demo
stamp="commit: $(git rev-parse HEAD)$(git diff --quiet HEAD -- . ':(exclude)logs' || echo ' (+ uncommitted changes)')"
python3 sw/demo/demo.py gen || exit 1
for t in fir band; do
  rtl="rtl/datapath/ips_cell.v rtl/control/sa_linear.v"; [ $t = band ] && rtl="rtl/datapath/ips_cell.v rtl/control/sa_hex.v"
  verilator --binary --timing -Wno-fatal -Wno-lint -Wno-style --top-module tb -Mdir build/demo/obj_$t \
    sw/demo/tb_$t.sv $rtl > build/demo/verilator_$t.log 2>&1 \
    || { tail -n 20 build/demo/verilator_$t.log >&2; echo "verilator build failed ($t)" >&2; exit 1; }
  build/demo/obj_$t/Vtb | tee build/demo/sim_$t.log | grep -q "^TB DONE" || { echo "simulation failed ($t)" >&2; exit 1; }
done
python3 sw/demo/demo.py check > build/demo/check.out; rc=$?
{ echo "$stamp"; cat logs/demo/check.txt; tail -n 1 build/demo/check.out; } > logs/demo/demo.log
rm -f logs/demo/check.txt
cat logs/demo/demo.log
exit $rc
