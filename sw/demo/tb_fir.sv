// Homer: demo testbench for sa_linear #(4). Replays build/demo/fir.stim (one line per clock edge,
// made by sw/demo/demo.py) and writes what the pins show just before each edge to build/demo/fir.out.
// Edge numbering follows spec section 4.2: edge 0 is the first rising edge with rst = 0.
`timescale 1ns/1ps
module tb;
  logic clk = 0, rst = 1;
  logic [31:0] a_in = 0;
  logic signed [7:0]  x_in = 0;
  logic signed [15:0] y_in = 0;
  wire  signed [15:0] y_out;
  wire  signed [7:0]  x_out;
  sa_linear #(.W(4)) dut (.clk(clk), .rst(rst), .a_in(a_in), .x_in(x_in), .y_in(y_in), .y_out(y_out), .x_out(x_out));

  integer fi, fo, n, e, r, k;
  integer av [0:3];
  integer xv, yv;
  string stim, outf;

  task tick; begin #5 clk = 1; #5 clk = 0; end endtask

  initial begin
    if (!$value$plusargs("STIM=%s", stim)) stim = "build/demo/fir.stim";
    if (!$value$plusargs("OUT=%s", outf)) outf = "build/demo/fir.out";
    fi = $fopen(stim, "r"); fo = $fopen(outf, "w");
    if (fi == 0 || fo == 0) begin $display("TB FAIL: cannot open files"); $finish; end
    r = $fscanf(fi, "%d", n);
    rst = 1; tick; tick; rst = 0;            // two reset edges, all inputs 0
    for (e = 0; e < n; e = e + 1) begin
      $fdisplay(fo, "%0d %0d %0d", e, y_out, x_out);   // state after edge e-1, i.e. what the host sees at edge e
      r = $fscanf(fi, "%d %d %d %d %d %d", av[0], av[1], av[2], av[3], xv, yv);
      for (k = 0; k < 4; k = k + 1) a_in[8*k +: 8] = av[k][7:0];
      x_in = xv[7:0]; y_in = yv[15:0];
      tick;
    end
    $fclose(fo);
    $display("TB DONE: %0d edges", n);
    $finish;
  end
endmodule
