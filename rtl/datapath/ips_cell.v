// ips_cell: inner product step processor (spec 4.1, blocks.md 2).
// On posedge clk: RA<=a_in, RB<=b_in, RC<=c_in + a_in*b_in (mod 2^16).
// Product and sum come from the inputs, not from ra/rb.
// Register names ra, rb, rc are a contract (tests read them).
module ips_cell (
  input  wire               clk,
  input  wire               rst,
  input  wire signed [7:0]  a_in,
  input  wire signed [7:0]  b_in,
  input  wire signed [15:0] c_in,
  output wire signed [7:0]  a_out,
  output wire signed [7:0]  b_out,
  output wire signed [15:0] c_out
);
  reg signed [7:0]  ra;
  reg signed [7:0]  rb;
  reg signed [15:0] rc;

  wire signed [15:0] prod = a_in * b_in;
  wire signed [15:0] sum  = c_in + prod;

  always @(posedge clk) begin
    if (rst) begin
      ra <= 8'sd0;
      rb <= 8'sd0;
      rc <= 16'sd0;
    end else begin
      ra <= a_in;
      rb <= b_in;
      rc <= sum;
    end
  end

  assign a_out = ra;
  assign b_out = rb;
  assign c_out = rc;
endmodule
