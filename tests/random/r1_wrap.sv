// R1 wrappers (Beru). Only expose each cell's RA/RB/RC (names are the contract of docs/blocks.md) as flat
// vectors so the C++ harness can compare every register at every edge. No logic of their own.
module r1_lin #(parameter W = 4) (
  input  wire              clk, rst,
  input  wire [8*W-1:0]    a_in,
  input  wire [7:0]        x_in,
  input  wire [15:0]       y_in,
  output wire [15:0]       y_out,
  output wire [7:0]        x_out,
  output wire [8*W-1:0]    ra_all, rb_all,
  output wire [16*W-1:0]   rc_all
);
  sa_linear #(.W(W)) dut (.clk(clk), .rst(rst), .a_in(a_in), .x_in(x_in), .y_in(y_in), .y_out(y_out), .x_out(x_out));
  genvar k;
  generate for (k = 1; k <= W; k = k + 1) begin : g
    assign ra_all[8*(k-1) +: 8]  = dut.g_cell[k].u_cell.ra;
    assign rb_all[8*(k-1) +: 8]  = dut.g_cell[k].u_cell.rb;
    assign rc_all[16*(k-1) +: 16] = dut.g_cell[k].u_cell.rc;
  end endgenerate
endmodule

module r1_hex #(parameter W1 = 4, parameter W2 = 4) (
  input  wire                         clk, rst,
  input  wire [8*W1-1:0]              a_in,
  input  wire [8*W2-1:0]              b_in,
  input  wire [16*(W1+W2-1)-1:0]      c_in,
  output wire [16*(W1+W2-1)-1:0]      c_out,
  output wire [8*W1-1:0]              a_out,
  output wire [8*W2-1:0]              b_out,
  output wire [8*W1*W2-1:0]           ra_all, rb_all,   // index u*W2+v
  output wire [16*W1*W2-1:0]          rc_all
);
  sa_hex #(.W1(W1), .W2(W2)) dut (.clk(clk), .rst(rst), .a_in(a_in), .b_in(b_in), .c_in(c_in),
                                  .c_out(c_out), .a_out(a_out), .b_out(b_out));
  genvar u, v;
  generate for (u = 0; u < W1; u = u + 1) begin : gu
    for (v = 0; v < W2; v = v + 1) begin : gv
      assign ra_all[8*(u*W2+v) +: 8]   = dut.g_u[u].g_v[v].u_cell.ra;
      assign rb_all[8*(u*W2+v) +: 8]   = dut.g_u[u].g_v[v].u_cell.rb;
      assign rc_all[16*(u*W2+v) +: 16] = dut.g_u[u].g_v[v].u_cell.rc;
    end
  end endgenerate
endmodule
