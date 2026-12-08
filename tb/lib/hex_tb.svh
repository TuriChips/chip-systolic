// verilator lint_off WIDTH
// verilator lint_off UNUSEDSIGNAL
// verilator lint_off UNUSEDPARAM
// verilator lint_off BLKSEQ
// verilator lint_off INITIALDLY
// verilator lint_off DECLFILENAME
// verilator lint_off STMTDLY
// sa_hex #(4,4) vector testbench body. The including tb.sv defines VEC_DIR, GEN_SET, QUIET, RUN_ALL.
module tb;
  localparam W1 = 4, W2 = 4, NC = W1 + W2 - 1;
  string curfile;
  `include "vecio.svh"
  reg clk = 0, rst = 1;
  reg  [8*W1-1:0] a_in = 0;
  reg  [8*W2-1:0] b_in = 0;
  reg  [16*NC-1:0] c_in = 0;
  wire [16*NC-1:0] c_out;
  wire [8*W1-1:0] a_out;
  wire [8*W2-1:0] b_out;
  sa_hex #(.W1(W1), .W2(W2)) dut (.clk(clk), .rst(rst), .a_in(a_in), .b_in(b_in), .c_in(c_in),
                                  .c_out(c_out), .a_out(a_out), .b_out(b_out));

  // every cell register, through the hierarchical names of docs/blocks.md section 4
  wire [7:0]  ra [0:W1*W2-1];
  wire [7:0]  rb [0:W1*W2-1];
  wire [15:0] rc [0:W1*W2-1];
  genvar gu, gv;
  generate for (gu = 0; gu < W1; gu = gu + 1) begin : g_pu
    for (gv = 0; gv < W2; gv = gv + 1) begin : g_pv
      assign ra[gu*W2+gv] = dut.g_u[gu].g_v[gv].u_cell.ra;
      assign rb[gu*W2+gv] = dut.g_u[gu].g_v[gv].u_cell.rb;
      assign rc[gu*W2+gv] = dut.g_u[gu].g_v[gv].u_cell.rc;
    end
  end endgenerate

  integer lines_run, edge_no, k, m;
  logic [15:0] mask;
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
        rst = tok[0][0]; a_in = tok[1][8*W1-1:0]; b_in = tok[2][8*W2-1:0]; c_in = tok[3][16*NC-1:0];
        chk = tok[4][2:0]; mask = tok[5][15:0];
        #5 clk = 1; #1;
        if (chk[0]) begin
          if (c_out !== tok[6][16*NC-1:0]) fail("c_out", edge_no, tok[6], c_out);
          if (a_out !== tok[7][8*W1-1:0])  fail("a_out", edge_no, tok[7], a_out);
          if (b_out !== tok[8][8*W2-1:0])  fail("b_out", edge_no, tok[8], b_out);
          total_checks += 3;
        end else if (chk[2]) begin
          for (m = 0; m < NC; m++)
            if (mask[m]) begin
              if (c_out[16*m +: 16] !== tok[6][16*m +: 16]) fail($sformatf("c_out lane %0d", m), edge_no, tok[6][16*m +: 16], c_out[16*m +: 16]);
              total_checks += 1;
            end
        end
        if (chk[1]) begin
          for (k = 0; k < W1*W2; k++) begin
            if (ra[k] !== tok[9 + 3*k][7:0])   fail($sformatf("cell (%0d,%0d) RA", k/W2, k%W2), edge_no, tok[9 + 3*k], ra[k]);
            if (rb[k] !== tok[10 + 3*k][7:0])  fail($sformatf("cell (%0d,%0d) RB", k/W2, k%W2), edge_no, tok[10 + 3*k], rb[k]);
            if (rc[k] !== tok[11 + 3*k][15:0]) fail($sformatf("cell (%0d,%0d) RC", k/W2, k%W2), edge_no, tok[11 + 3*k], rc[k]);
          end
          total_checks += 3 * W1 * W2;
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
