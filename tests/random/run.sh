#!/bin/sh
# R1 runner (Beru). Usage: tests/random/run.sh <lin W | hex W1 W2> [edges] [seed]
#   env RTL=<dir with ips_cell.v sa_linear.v sa_hex.v>  (default: the repo's rtl/)   OUT=<build dir>
# No arguments: smoke run (7 sizes, 1e5 edges) for `make test`. Examples: tests/random/run.sh lin 4 1000000     tests/random/run.sh hex 4 4 1000000 7
set -e
HERE=$(cd "$(dirname "$0")" && pwd); ROOT=$(cd "$HERE/../.." && pwd)
RTL=${RTL:-$ROOT/rtl}; OUT=${OUT:-$ROOT/build/random}
kind=$1; [ $# -gt 0 ] && shift
if [ -z "$kind" ]; then   # no arguments = the toolchain's `make test` hook: a short smoke run, nonzero if any size fails
  E=${R1_SMOKE_EDGES:-100000}; fail=0
  for a in "lin 1" "lin 4" "lin 8" "hex 1 1" "hex 3 5" "hex 5 3" "hex 8 8"; do
    out=$("$0" $a $E 1) || fail=1; echo "$out" | tail -40
  done
  [ $fail -eq 0 ] && echo "R1 SMOKE: PASS" || echo "R1 SMOKE: FAIL"; exit $fail
fi
if [ "$kind" = lin ]; then W=$1; shift; tag=lin_$W; top=r1_lin; defs="-GW=$W -CFLAGS -DSA_W=$W"; rtlf="$RTL/datapath/ips_cell.v $RTL/control/sa_linear.v"
elif [ "$kind" = hex ]; then W1=$1; W2=$2; shift 2; tag=hex_${W1}x${W2}; top=r1_hex; defs="-GW1=$W1 -GW2=$W2 -CFLAGS -DHEX -CFLAGS -DSA_W1=$W1 -CFLAGS -DSA_W2=$W2"; rtlf="$RTL/datapath/ips_cell.v $RTL/control/sa_hex.v"
else echo "usage: $0 lin W | hex W1 W2 [edges] [seed]"; exit 2; fi
edges=${1:-1000000}; seed=${2:-1}
D="$OUT/$tag"; mkdir -p "$D"
verilator --cc --exe --build -Mdir "$D" --top-module $top -Wno-fatal -Wno-WIDTH --x-initial unique --x-assign unique \
  $defs -CFLAGS -O2 -CFLAGS -std=c++17 -CFLAGS "-I$ROOT/ref" \
  $rtlf "$HERE/r1_wrap.sv" "$HERE/r1.cpp" "$ROOT/ref/sa_ref.c" -o r1 >"$D/build.log" 2>&1 || { tail -30 "$D/build.log"; exit 3; }
"$D/r1" +edges=$edges +seed=$seed
