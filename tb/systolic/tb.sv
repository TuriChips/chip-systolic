// verilator lint_off WIDTH
// verilator lint_off UNUSEDSIGNAL
// verilator lint_off BLKSEQ
// verilator lint_off STMTDLY
// verilator lint_off DECLFILENAME
// S1: the die runs an L2 and an H2 problem at the same time; each array's pins and every cell register
// match the stand-alone expectation (spec 8 S1). Registers read through docs/blocks.md section 5 names.
module tb;
  string curfile;
  `include "vecio.svh"
  reg clk = 0, rst = 1;
  reg [31:0] mv_a_in = 0, mm_a_in = 0, mm_b_in = 0;
  reg [7:0] mv_x_in = 0;
  reg [15:0] mv_y_in = 0;
  reg [111:0] mm_c_in = 0;
  wire [15:0] mv_y_out; wire [7:0] mv_x_out;
  wire [111:0] mm_c_out; wire [31:0] mm_a_out, mm_b_out;
  systolic dut (.clk(clk), .rst(rst), .mv_a_in(mv_a_in), .mv_x_in(mv_x_in), .mv_y_in(mv_y_in),
                .mv_y_out(mv_y_out), .mv_x_out(mv_x_out), .mm_a_in(mm_a_in), .mm_b_in(mm_b_in),
                .mm_c_in(mm_c_in), .mm_c_out(mm_c_out), .mm_a_out(mm_a_out), .mm_b_out(mm_b_out));
  wire [7:0] lra [1:4]; wire [7:0] lrb [1:4]; wire [15:0] lrc [1:4];
  wire [7:0] hra [0:15]; wire [7:0] hrb [0:15]; wire [15:0] hrc [0:15];
  genvar gk, gu, gv;
  generate
    for (gk = 1; gk <= 4; gk = gk + 1) begin : g_l
      assign lra[gk] = dut.u_mv.g_cell[gk].u_cell.ra;
      assign lrb[gk] = dut.u_mv.g_cell[gk].u_cell.rb;
      assign lrc[gk] = dut.u_mv.g_cell[gk].u_cell.rc;
    end
    for (gu = 0; gu < 4; gu = gu + 1) begin : g_hu
      for (gv = 0; gv < 4; gv = gv + 1) begin : g_hv
        assign hra[gu*4+gv] = dut.u_mm.g_u[gu].g_v[gv].u_cell.ra;
        assign hrb[gu*4+gv] = dut.u_mm.g_u[gu].g_v[gv].u_cell.rb;
        assign hrc[gu*4+gv] = dut.u_mm.g_u[gu].g_v[gv].u_cell.rc;
      end
    end
  endgenerate
  integer nlines, k;
  initial begin
    fails = 0; total_checks = 0;
    curfile = "S1 die (die.vec)";
    if ($system("python3 -I tests/gen/gen.py die build/vec/die") != 0) begin fails++; $display("FAIL: vector generator failed"); $finish; end
    fd = $fopen("build/vec/die/die.vec", "r");
    if (fd == 0) begin $display("FAIL cannot open vector file"); $finish; end
    nlines = 0;
    while ($fgets(line, fd) > 0) begin
      if (line.getc(0) != "#") begin
        split_line(line);
        rst = tok[0][0]; mv_a_in = tok[1][31:0]; mv_x_in = tok[2][7:0]; mv_y_in = tok[3][15:0];
        mm_a_in = tok[4][31:0]; mm_b_in = tok[5][31:0]; mm_c_in = tok[6][111:0];
        #5 clk = 1; #1;
        // tok[7] chk; linear: 8 y_out, 9 x_out, 10.. regs(12); hex: 22 cmask, 23 c_out, 24 a_out, 25 b_out, 26.. regs(48)
        if (mv_y_out !== tok[8][15:0]) fail("mv_y_out", nlines, tok[8], mv_y_out);
        if (mv_x_out !== tok[9][7:0])  fail("mv_x_out", nlines, tok[9], mv_x_out);
        for (k = 1; k <= 4; k++) begin
          if (lra[k] !== tok[10 + 3*(k-1)][7:0])  fail($sformatf("mv cell %0d RA", k), nlines, tok[10 + 3*(k-1)], lra[k]);
          if (lrb[k] !== tok[11 + 3*(k-1)][7:0])  fail($sformatf("mv cell %0d RB", k), nlines, tok[11 + 3*(k-1)], lrb[k]);
          if (lrc[k] !== tok[12 + 3*(k-1)][15:0]) fail($sformatf("mv cell %0d RC", k), nlines, tok[12 + 3*(k-1)], lrc[k]);
        end
        if (mm_c_out !== tok[23][111:0]) fail("mm_c_out", nlines, tok[23], mm_c_out);
        if (mm_a_out !== tok[24][31:0])  fail("mm_a_out", nlines, tok[24], mm_a_out);
        if (mm_b_out !== tok[25][31:0])  fail("mm_b_out", nlines, tok[25], mm_b_out);
        for (k = 0; k < 16; k++) begin
          if (hra[k] !== tok[26 + 3*k][7:0])  fail($sformatf("mm cell %0d RA", k), nlines, tok[26 + 3*k], hra[k]);
          if (hrb[k] !== tok[27 + 3*k][7:0])  fail($sformatf("mm cell %0d RB", k), nlines, tok[27 + 3*k], hrb[k]);
          if (hrc[k] !== tok[28 + 3*k][15:0]) fail($sformatf("mm cell %0d RC", k), nlines, tok[28 + 3*k], hrc[k]);
        end
        #4 clk = 0;
        total_checks += 5 + 12 + 48; nlines++;
      end
    end
    $display("%0d edges, %0d checks, %0d failures", nlines, total_checks, fails);
    if (nlines < 9000) begin fails++; $display("FAIL: only %0d edges ran, expected >= 9000", nlines); end
    if (fails == 0) $display("PASS: S1, %0d checks", total_checks);
    else $display("FAIL: %0d failures", fails);
    $finish;
  end
endmodule
