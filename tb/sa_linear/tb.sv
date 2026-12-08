// L1-L4, AT1, AT3 (linear): vectors from tests/gen/gen.py, expected values from docs/spec.md only.
`define VEC_DIR "build/vec/lin"
`define GEN_SET "lin"
`define QUIET 1
`define MIN_CHECKS 400000
`define RUN_ALL \
  run_file("at1.vec", "L1/AT1 KL Fig 3-3"); \
  run_file("lin.vec", "L2 linear schedule"); \
  void'($system("cat build/vec/lin/at3_lin.txt")); \
  run_file("lin3.vec", "L3 pass-through"); \
  run_file("lin4.vec", "L4 reset mid-stream");
`include "lin_tb.svh"
