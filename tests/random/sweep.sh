#!/bin/sh
# R1 full sweep (spec 8): W in {1,2,3,4,5,8}, (W1,W2) in {1..5,8}^2, EDGES edges each (default 1e6).
# Usage: heavy tests/random/sweep.sh [edges] [seed]   Log: stdout. Exit 1 if any size has a difference.
HERE=$(cd "$(dirname "$0")" && pwd); E=${1:-1000000}; S=${2:-1}; fail=0
for w in 1 2 3 4 5 8; do out=$("$HERE/run.sh" lin $w $E $S) || fail=1; echo "$out" | tail -40; done
for a in 1 2 3 4 5 8; do for b in 1 2 3 4 5 8; do out=$("$HERE/run.sh" hex $a $b $E $S) || fail=1; echo "$out" | tail -40; done; done
[ $fail -eq 0 ] && echo "R1 SWEEP: PASS" || echo "R1 SWEEP: FAIL"
[ $fail -eq 0 ]
