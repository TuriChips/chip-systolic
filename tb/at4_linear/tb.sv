// AT4 (linear): 10,000 random problems + 1,000 dense 2x2, results vs NumPy (version printed in the log).
`define VEC_DIR "build/vec/at4lin"
`define GEN_SET "at4lin"
`define QUIET 1
`define MIN_CHECKS 100000
`define RUN_ALL run_file("at4lin.vec", "AT4 linear vs NumPy");
`include "lin_tb.svh"
