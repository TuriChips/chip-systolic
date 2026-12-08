// systolic: the die. sa_linear #(4) and sa_hex #(4,4) side by side (spec 2.3, blocks.md section 5).
/* verilator lint_off DECLFILENAME */
module systolic (
  input  wire         clk,
  input  wire         rst,
  // sa_linear #(4)
  input  wire [31:0]  mv_a_in,
  input  wire [7:0]   mv_x_in,
  input  wire [15:0]  mv_y_in,
  output wire [15:0]  mv_y_out,
  output wire [7:0]   mv_x_out,
  // sa_hex #(4,4)
  input  wire [31:0]  mm_a_in,
  input  wire [31:0]  mm_b_in,
  input  wire [111:0] mm_c_in,
  output wire [111:0] mm_c_out,
  output wire [31:0]  mm_a_out,
  output wire [31:0]  mm_b_out
);
  sa_linear #(.W(4)) u_mv (
    .clk   (clk),
    .rst   (rst),
    .a_in  (mv_a_in),
    .x_in  (mv_x_in),
    .y_in  (mv_y_in),
    .y_out (mv_y_out),
    .x_out (mv_x_out)
  );

  sa_hex #(.W1(4), .W2(4)) u_mm (
    .clk   (clk),
    .rst   (rst),
    .a_in  (mm_a_in),
    .b_in  (mm_b_in),
    .c_in  (mm_c_in),
    .c_out (mm_c_out),
    .a_out (mm_a_out),
    .b_out (mm_b_out)
  );
endmodule
