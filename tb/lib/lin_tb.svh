// verilator lint_off WIDTH
// verilator lint_off UNUSEDSIGNAL
// verilator lint_off UNUSEDPARAM
// verilator lint_off BLKSEQ
// verilator lint_off INITIALDLY
// verilator lint_off CASEINCOMPLETE
// verilator lint_off MULTIDRIVEN
// verilator lint_off DECLFILENAME
// verilator lint_off STMTDLY
// sa_linear #(4) vector testbench body. The including tb.sv defines VEC_DIR, GEN_SET, RUN_ALL.
module tb;
  localparam W = 4;
  string curfile;
  `include "vecio.svh"
  reg clk = 0, rst = 1;
  reg  [8*W-1:0] a_in = 0;
  reg  [7:0]  x_in = 0;
  reg  [15:0] y_in = 0;
  wire [15:0] y_out;
  wire [7:0]  x_out;
  sa_linear #(.W(W)) dut (.clk(clk), .rst(rst), .a_in(a_in), .x_in(x_in), .y_in(y_in), .y_out(y_out), .x_out(x_out));

  // every cell register, through the hierarchical names of docs/blocks.md section 3
  wire [7:0]  ra [1:W];
  wire [7:0]  rb [1:W];
  wire [15:0] rc [1:W];
  genvar gk;
  generate for (gk = 1; gk <= W; gk = gk + 1) begin : g_probe
    assign ra[gk] = dut.g_cell[gk].u_cell.ra;
    assign rb[gk] = dut.g_cell[gk].u_cell.rb;
    assign rc[gk] = dut.g_cell[gk].u_cell.rc;
  end endgenerate

  integer lines_run, edge_no, k;
  task automatic run_file(input string name, input string label);
    integer chk;
    curfile = {label, " (", name, ")"};
    fd = $fopen({`VEC_DIR, "/", name}, "r");
    if (fd == 0) begin $display("FAIL cannot open %s/%s", `VEC_DIR, name); fails++; return; end
    lines_run = 0; edge_no = 0;
    while ($fgets(line, fd) > 0) begin
      if (line.getc(0) == "#") begin
        if (!(`QUIET)) $display("%s", line.substr(0, line.len() - 2));
        edge_no = 0;
      end else begin
        split_line(line);
        rst = tok[0][0]; a_in = tok[1][8*W-1:0]; x_in = tok[2][7:0]; y_in = tok[3][15:0];
        chk = tok[4][2:0];
        #5 clk = 1; #1;
        if (chk[0]) begin
          if (y_out !== tok[5][15:0]) fail("y_out", edge_no, tok[5], y_out);
          if (x_out !== tok[6][7:0])  fail("x_out", edge_no, tok[6], x_out);
          total_checks += 2;
        end
        if (chk[2] && !chk[0]) begin
          if (y_out !== tok[5][15:0]) fail("y_out", edge_no, tok[5], y_out);
          total_checks += 1;
        end
        if (chk[1]) begin
          for (k = 1; k <= W; k++) begin
            if (ra[k] !== tok[7 + 3*(k-1)][7:0])   fail($sformatf("cell %0d RA", k), edge_no, tok[7 + 3*(k-1)], ra[k]);
            if (rb[k] !== tok[8 + 3*(k-1)][7:0])   fail($sformatf("cell %0d RB", k), edge_no, tok[8 + 3*(k-1)], rb[k]);
            if (rc[k] !== tok[9 + 3*(k-1)][15:0])  fail($sformatf("cell %0d RC", k), edge_no, tok[9 + 3*(k-1)], rc[k]);
          end
          total_checks += 3 * W;
        end
        #4 clk = 0;
        lines_run++;
        if (!rst) edge_no++; else edge_no = 0;
      end
    end
    $fclose(fd);
    $display("%s: %0d edges run, running total checks %0d, fails %0d", curfile, lines_run, total_checks, fails);
  endtask

  initial begin
    fails = 0; total_checks = 0;
    if ($system({"python3 -I tests/gen/gen.py ", `GEN_SET, " ", `VEC_DIR}) != 0) begin fails++; $display("FAIL: vector generator failed"); $finish; end
    `RUN_ALL
    if (total_checks < `MIN_CHECKS) begin fails++; $display("FAIL: only %0d checks ran, expected >= %0d", total_checks, `MIN_CHECKS); end
    if (fails == 0) $display("PASS: %0d checks, 0 failures", total_checks);
    else $display("FAIL: %0d failures in %0d checks", fails, total_checks);
    $finish;
  end
endmodule
