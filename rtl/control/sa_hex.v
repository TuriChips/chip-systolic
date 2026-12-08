// sa_hex: W1 x W2 ips_cells, hexagonal connection (KL Fig 4-2). Wiring only, no logic.
// See docs/blocks.md section 4. Cell (u,v): a flows v->v+1, b flows u->u+1, c flows (u+1,v+1)->(u,v).
module sa_hex #(
  parameter W1 = 4,
  parameter W2 = 4
) (
  input  wire                         clk,
  input  wire                         rst,
  input  wire [8*W1-1:0]              a_in,
  input  wire [8*W2-1:0]              b_in,
  input  wire [16*(W1+W2-1)-1:0]      c_in,
  output wire [16*(W1+W2-1)-1:0]      c_out,
  output wire [8*W1-1:0]              a_out,
  output wire [8*W2-1:0]              b_out
);
  // Per-cell outputs, flattened index u*W2+v.
  wire signed [7:0]  a_o [0:W1*W2-1];
  wire signed [7:0]  b_o [0:W1*W2-1];
  wire signed [15:0] c_o [0:W1*W2-1];

  genvar u, v;
  generate
    for (u = 0; u < W1; u = u + 1) begin : g_u
      for (v = 0; v < W2; v = v + 1) begin : g_v
        localparam M = u - v + W2 - 1;  // c lane of this cell's diagonal

        wire signed [7:0]  a_i;
        wire signed [7:0]  b_i;
        wire signed [15:0] c_i;

        if (v == 0) begin : g_a_edge
          assign a_i = a_in[8*u +: 8];
        end else begin : g_a_int
          assign a_i = a_o[u*W2 + v-1];
        end

        if (u == 0) begin : g_b_edge
          assign b_i = b_in[8*v +: 8];
        end else begin : g_b_int
          assign b_i = b_o[(u-1)*W2 + v];
        end

        if (u < W1-1 && v < W2-1) begin : g_c_int
          assign c_i = c_o[(u+1)*W2 + v+1];
        end else begin : g_c_entry
          assign c_i = c_in[16*M +: 16];
        end

        ips_cell u_cell (
          .clk   (clk),
          .rst   (rst),
          .a_in  (a_i),
          .b_in  (b_i),
          .c_in  (c_i),
          .a_out (a_o[u*W2 + v]),
          .b_out (b_o[u*W2 + v]),
          .c_out (c_o[u*W2 + v])
        );

        // Exit cells (u == 0 or v == 0) drive their diagonal's c_out lane.
        if (u == 0 || v == 0) begin : g_c_exit
          assign c_out[16*M +: 16] = c_o[u*W2 + v];
        end
        if (v == W2-1) begin : g_a_exit
          assign a_out[8*u +: 8] = a_o[u*W2 + v];
        end
        if (u == W1-1) begin : g_b_exit
          assign b_out[8*v +: 8] = b_o[u*W2 + v];
        end
      end
    end
  endgenerate
endmodule
