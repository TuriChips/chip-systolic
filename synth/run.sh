#!/usr/bin/env bash
# Leo: sky130 (sky130_fd_sc_hd, tt_025C_1v80) synthesis of each systolic block, the die, and sa_hex #(8,8) (informational).
# Usage: source <toolchain>/scripts/eda-env.sh; synth/run.sh   -> synth/report.txt, synth/logs/<row>.{yosys.log,stat.txt,sta.log}
# Env: TOP (default systolic), PERIOD_NS (default 10, a stand-in: the spec has no electrical timing), ROWS=list.
# No placement or wire load: timing is gates only. Rows are name:top:files[:chparam]  (chparam = "W1=8,W2=8" style).
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
S=${PDK_ROOT:-/nonexistent}/sky130A/libs.ref/sky130_fd_sc_hd
if [ ! -f "$S/lib/sky130_fd_sc_hd__tt_025C_1v80.lib" ] || ! command -v openroad >/dev/null || ! command -v yosys >/dev/null; then
  echo "synth: SKIP, sky130 liberty, openroad or yosys not available (needs toolchain install_layout_tools.sh, then source scripts/eda-env.sh). Committed synth/report.txt and logs left untouched."
  exit 0
fi
D=synth; L=$D/logs; mkdir -p $L; W=$(mktemp -d); trap 'rm -rf $W' EXIT
TOP=${TOP:-systolic}; PERIOD_NS=${PERIOD_NS:-10}; export PERIOD_NS
python3 -I $D/sky130/filter_lib.py $S/lib/sky130_fd_sc_hd__tt_025C_1v80.lib $W/f.lib > $L/filter_lib.log
IPS=rtl/datapath/ips_cell.v; LIN=rtl/control/sa_linear.v; HEX=rtl/control/sa_hex.v
SRC=$(grep -v '^\s*\(#\|//\|+\|$\)' rtl/files.f | tr '\n' ' ')
# label|top module|files|parameter overrides (module-level, comma list of NAME=value)
ROWS=${ROWS:-"ips_cell|ips_cell|$IPS|
sa_linear#4|sa_linear|$LIN $IPS|W=4
sa_hex#4,4|sa_hex|$HEX $IPS|W1=4,W2=4
$TOP|$TOP|$SRC|
sa_hex#8,8|sa_hex|$HEX $IPS|W1=8,W2=8"}

run_one() { # label top files params
  local n=$1 top=$2 src=$3 par=$4 cp=""
  for kv in ${par//,/ }; do cp="$cp chparam -set ${kv%%=*} ${kv#*=} $top;"; done
  yosys -l $L/$n.yosys.log -q -p "read_liberty -lib $W/f.lib; read_verilog $src; $cp
   hierarchy -check -top $top; proc; flatten; opt; wreduce; alumacc; opt; memory -nomap -nordff; memory_map; opt -full; techmap; opt -fast;
   dfflegalize -cell \$_DFF_P_ 01 -cell \$_DLATCH_P_ x;
   dfflibmap -liberty $W/f.lib; abc -D $((PERIOD_NS*1000)) -liberty $W/f.lib; opt_clean -purge; check -assert;
   tee -o $L/$n.stat.txt stat -liberty $W/f.lib; rename -top mapped_top; write_verilog -noattr -noexpr $W/$n.v"
  TOP=mapped_top LIB=$W/f.lib NETLIST=$W/$n.v openroad -no_init -exit $D/sta.tcl > $L/$n.sta.log 2>&1
}
row() {
  local n=$1 st=$L/$1.stat.txt cells flops lat area arr slack
  cells=$(awk '/Number of cells/{print $NF; exit}' $st)
  flops=$(awk '/__(dfxtp|dfrtp|dfstp|dfxbp|dfrbp|dfbbp)/{s+=$NF} END{print s+0}' $st)
  lat=$(awk '/__(dlx|dlr)/{s+=$NF} END{print s+0}' $st)
  area=$(awk '/Chip area/{print $NF}' $st)
  arr=$(awk '/data arrival time/{print $1; exit}' $L/$n.sta.log)
  slack=$(awk '/slack/{print $1; exit}' $L/$n.sta.log)
  printf '%-12s %8s %7s %6s %12s  %s (slack %s at %s ns)\n' $n "$cells" "$flops" "$lat" "$area" "${arr:-n/a}" "${slack:-n/a}" $PERIOD_NS
}
{
echo "systolic synthesis, sky130_fd_sc_hd tt_025C_1v80, yosys $(yosys -V | cut -d' ' -f2), clock $PERIOD_NS ns, ideal wires. Toolchain $(sed -n "s/^TOOLCHAIN_REF ?= *//p" Makefile) (Makefile pin); RTL = $(git rev-parse --short HEAD)."
printf '%-12s %8s %7s %6s %12s  %s\n' row cells flops latch area_um2 "worst path: data arrival ns (slack)"
while IFS='|' read -r n top files par; do
  [ -n "$n" ] || continue
  run_one "$n" "$top" "$files" "$par"; row "$n"
done <<< "$ROWS"
echo
echo "check -assert held on every row (no latches, no undriven or multiply driven nets)."
echo "== warnings"; grep -H -i 'warning' $L/*.yosys.log | sed 's|^synth/logs/||; s|\.yosys\.log:|: |' | grep -v -e 'combinational (run' -e 'unsupported expression' || echo none
} | tee $D/report.txt
