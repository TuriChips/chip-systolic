// sa_linear: W ips_cells in a line (KL Fig 3-2). Wiring only, no logic. See docs/blocks.md section 3.
module sa_linear #(
  parameter W = 4
) (
  input  wire                clk,
  input  wire                rst,
  input  wire [8*W-1:0]      a_in,
  input  wire signed [7:0]   x_in,
  input  wire signed [15:0]  y_in,
  output wire signed [15:0]  y_out,
  output wire signed [7:0]   x_out
);
  // Index 1..W. b_w[k] = cell k's b_out, c_w[k] = cell k's c_out.
  // b_w[0] is x_in, c_w[W+1] is y_in (the two boundary feeds).
  wire signed [7:0]  b_w [0:W];
  wire signed [15:0] c_w [1:W+1];

  assign b_w[0]   = x_in;
  assign c_w[W+1] = y_in;
  assign y_out    = c_w[1];
  assign x_out    = b_w[W];

  genvar k;
  generate
    for (k = 1; k <= W; k = k + 1) begin : g_cell
      wire signed [7:0] a_unused;  // cell's a_out is not a pin (spec 2.1)
      ips_cell u_cell (
        .clk   (clk),
        .rst   (rst),
        .a_in  (a_in[8*k-1 -: 8]),
        .b_in  (b_w[k-1]),
        .c_in  (c_w[k+1]),
        .a_out (a_unused),
        .b_out (b_w[k]),
        .c_out (c_w[k])
      );
    end
  endgenerate
endmodule
