#!/bin/sh
# R1 mutation check (Beru): the harness must FAIL on each of these broken copies of the RTL.
# Usage: tests/random/mutants.sh [edges]   (env RTL as in run.sh). A mutant that PASSES is a hole in R1.
HERE=$(cd "$(dirname "$0")" && pwd); ROOT=$(cd "$HERE/../.." && pwd)
RTL=${RTL:-$ROOT/rtl}; E=${1:-60000}; T=$(mktemp -d); holes=0; n=0
mut() { # name file sed-expr kind args...
  name=$1; f=$2; ex=$3; shift 3
  rm -rf "$T/r"; mkdir -p "$T/r"; cp -r "$RTL/datapath" "$RTL/control" "$T/r/"
  sed -i -E "$ex" "$T/r/$f"
  if cmp -s "$T/r/$f" "$RTL/$f"; then echo "MUTANT $name: sed changed nothing (stale pattern)"; holes=$((holes+1)); return; fi
  n=$((n+1))
  if RTL="$T/r" OUT="$T/b" "$HERE/run.sh" "$@" $E 3 >"$T/log" 2>&1; then echo "MUTANT $name: SURVIVED (R1 hole!)"; holes=$((holes+1)); else
    if grep -q 'DIFF\|differences=[1-9]' "$T/log"; then echo "MUTANT $name: killed"; else echo "MUTANT $name: build/other failure"; tail -3 "$T/log"; holes=$((holes+1)); fi; fi
}
mut cell-async-reset      datapath/ips_cell.v 's/always @\(posedge clk\)/always @(posedge clk or posedge rst)/' lin 4
mut cell-negedge-clock    datapath/ips_cell.v 's/always @\(posedge clk\)/always @(negedge clk)/' lin 4
mut cell-rc-uses-ra-rb    datapath/ips_cell.v 's/wire signed \[15:0\] prod = a_in \* b_in;/wire signed [15:0] prod = ra * rb;/' lin 4
mut cell-unsigned-b       datapath/ips_cell.v 's/wire signed \[15:0\] prod = a_in \* b_in;/wire signed [15:0] prod = a_in * $signed({1'"'"'b0,b_in[6:0]});/' lin 4
mut cell-reset-keeps-rc   datapath/ips_cell.v 's/rc <= 16.sd0;/rc <= rc;/' lin 3
mut cell-reset-keeps-rb   datapath/ips_cell.v 's/rb <= 8.sd0;/rb <= rb;/' lin 2
mut cell-sum-15bit        datapath/ips_cell.v 's/rc <= sum;/rc <= {sum[15], sum[14:0]} \& 16'"'"'h7fff | (sum[15] ? 16'"'"'h8000 : 16'"'"'h0) ^ 16'"'"'h0001 * (c_in == 16'"'"'sh7fff);/' lin 4
mut lin-x-out-wrong-cell  control/sa_linear.v 's/assign x_out    = b_w\[W\];/assign x_out    = b_w[W-1];/' lin 4
mut lin-c-flows-wrong     control/sa_linear.v 's/\.c_in  \(c_w\[k\+1\]\)/.c_in  (c_w[k])/' lin 4
mut lin-lane-swap         control/sa_linear.v 's/a_in\[8\*k-1 -: 8\]/a_in[8*(W-k+1)-1 -: 8]/' lin 4
mut hex-c-wrong-diagonal  control/sa_hex.v 's/c_o\[\(u\+1\)\*W2 \+ v\+1\]/c_o[(u+1)*W2 + v]/' hex 4 4
mut hex-a-exit-wrong-col  control/sa_hex.v 's/if \(v == W2-1\) begin : g_a_exit/if (v == 0) begin : g_a_exit/' hex 3 5
mut hex-b-in-swapped      control/sa_hex.v 's/assign b_i = b_o\[\(u-1\)\*W2 \+ v\];/assign b_i = b_o[(u-1)*W2 + (v+1) % W2];/' hex 4 4
mut hex-c-entry-lane      control/sa_hex.v 's/localparam M = u - v \+ W2 - 1;/localparam M = v - u + W1 - 1;/' hex 3 5
echo "R1 mutation check: $n mutants run, $holes hole(s)"
rm -rf "$T"
[ $holes -eq 0 ]
