// verilator lint_off WIDTH
// verilator lint_off UNUSEDSIGNAL
// verilator lint_off BLKSEQ
// verilator lint_off STMTDLY
// verilator lint_off DECLFILENAME
// C1 cell arithmetic and C2 reset. Vectors from tests/gen/gen.py (spec 4.1, 5, 8). Line: rst a b c ra rb rc.
module tb;
  string curfile;
  `include "vecio.svh"
  reg clk = 0, rst = 1;
  reg  signed [7:0]  a = 0, b = 0;
  reg  signed [15:0] c = 0;
  wire signed [7:0]  ao, bo;
  wire signed [15:0] co;
  ips_cell dut (.clk(clk), .rst(rst), .a_in(a), .b_in(b), .c_in(c), .a_out(ao), .b_out(bo), .c_out(co));
  integer n, nlines;
  reg [7:0] pra, prb; reg [15:0] prc;
  task automatic main;
    fails = 0; total_checks = 0;
    curfile = "C1/C2 (cell.vec)";
    if ($system("python3 -I tests/gen/gen.py cell build/vec/cell") != 0) begin fails++; $display("FAIL: vector generator failed"); $finish; end
    fd = $fopen("build/vec/cell/cell.vec", "r");
    if (fd == 0) begin $display("FAIL cannot open vector file"); $finish; end
    nlines = 0;
    n = $fgets(line, fd);
    while (n > 0) begin
      split_line(line);
      rst = tok[0][0]; a = tok[1][7:0]; b = tok[2][7:0]; c = tok[3][15:0];
      // spec 2, 5: inputs (rst included) act only at the rising edge. Registers must hold until clk rises.
      #1;
      if (nlines > 0) begin
        if (ao !== pra) fail("RA changed before edge (async rst?)", nlines, pra, ao);
        if (bo !== prb) fail("RB changed before edge (async rst?)", nlines, prb, bo);
        if (co !== prc) fail("RC changed before edge (async rst?)", nlines, prc, co);
        total_checks += 3;
      end
      #4 clk = 1; #1;
      if (ao !== tok[4][7:0])  fail("RA", nlines, tok[4], ao);
      if (bo !== tok[5][7:0])  fail("RB", nlines, tok[5], bo);
      if (co !== tok[6][15:0]) fail("RC", nlines, tok[6], co);
      pra = tok[4][7:0]; prb = tok[5][7:0]; prc = tok[6][15:0];
      #4 clk = 0;
      total_checks += 3; nlines++;
    n = $fgets(line, fd);
    end
    $display("%0d edges, %0d checks, %0d failures", nlines, total_checks, fails);
    if (nlines < 100000) begin fails++; $display("FAIL: only %0d edges ran, expected >= 100000", nlines); end
    if (fails == 0) $display("PASS: C1, C2");
    else $display("FAIL: %0d failures", fails);
  endtask
  initial begin
    main;
    $finish;
  end
endmodule
