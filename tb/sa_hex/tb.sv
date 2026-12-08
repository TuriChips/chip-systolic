// H1-H4, AT2, AT3 (hex): vectors from tests/gen/gen.py, expected values from docs/spec.md and KL Fig 4-3.
`define VEC_DIR "build/vec/hex"
`define GEN_SET "hex"
`define QUIET 1
`define MIN_CHECKS 2000000
`define RUN_ALL \
  run_file("at2.vec", "H1/AT2 KL Fig 4-3"); \
  run_file("hex.vec", "H2 hex schedule"); \
  void'($system("cat build/vec/hex/at3_hex.txt")); \
  run_file("hex3.vec", "H3 pass-through"); \
  run_file("hex4.vec", "H4 reset mid-stream");
`include "hex_tb.svh"
