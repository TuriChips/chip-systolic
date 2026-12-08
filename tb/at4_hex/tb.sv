// AT4 (hex): 10,000 random problems + 1,000 dense 2x2, c_ij vs NumPy (version printed in the log).
`define VEC_DIR "build/vec/at4hex"
`define GEN_SET "at4hex"
`define QUIET 1
`define MIN_CHECKS 300000
`define RUN_ALL run_file("at4hex.vec", "AT4 hex vs NumPy");
`include "hex_tb.svh"
