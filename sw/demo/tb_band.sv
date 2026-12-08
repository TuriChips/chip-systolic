// Homer: demo testbench for sa_hex #(4,4). Replays build/demo/band.stim (one line per clock edge,
// made by sw/demo/demo.py) and writes c_out as seen just before each edge to build/demo/band.out.
// Edge numbering follows spec section 4.2: edge 0 is the first rising edge with rst = 0.
`timescale 1ns/1ps
module tb;
  logic clk = 0, rst = 1;
  logic [31:0]  a_in = 0, b_in = 0;
  logic [111:0] c_in = 0;
  wire  [111:0] c_out;
  wire  [31:0]  a_out, b_out;
  sa_hex #(.W1(4), .W2(4)) dut (.clk(clk), .rst(rst), .a_in(a_in), .b_in(b_in), .c_in(c_in),
                                .c_out(c_out), .a_out(a_out), .b_out(b_out));

  integer fi, fo, n, e, r, k;
  integer av [0:3];
  integer bv [0:3];
  integer cv [0:6];
  string stim, outf;

  task tick; begin #5 clk = 1; #5 clk = 0; end endtask

  initial begin
    if (!$value$plusargs("STIM=%s", stim)) stim = "build/demo/band.stim";
    if (!$value$plusargs("OUT=%s", outf)) outf = "build/demo/band.out";
    fi = $fopen(stim, "r"); fo = $fopen(outf, "w");
    if (fi == 0 || fo == 0) begin $display("TB FAIL: cannot open files"); $finish; end
    r = $fscanf(fi, "%d", n);
    rst = 1; tick; tick; rst = 0;
    for (e = 0; e < n; e = e + 1) begin
      $write("");
      $fwrite(fo, "%0d", e);
      for (k = 0; k < 7; k = k + 1) $fwrite(fo, " %0d", $signed(c_out[16*k +: 16]));
      $fwrite(fo, "\n");
      for (k = 0; k < 4; k = k + 1) r = $fscanf(fi, "%d", av[k]);
      for (k = 0; k < 4; k = k + 1) r = $fscanf(fi, "%d", bv[k]);
      for (k = 0; k < 7; k = k + 1) r = $fscanf(fi, "%d", cv[k]);
      for (k = 0; k < 4; k = k + 1) begin a_in[8*k +: 8] = av[k][7:0]; b_in[8*k +: 8] = bv[k][7:0]; end
      for (k = 0; k < 7; k = k + 1) c_in[16*k +: 16] = cv[k][15:0];
      tick;
    end
    $fclose(fo);
    $display("TB DONE: %0d edges", n);
    $finish;
  end
endmodule
