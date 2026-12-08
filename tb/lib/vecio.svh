// Vector-file reader shared by the systolic testbenches (Titus). Format: tests/gen/gen.py header.
// tok[i] = i-th whitespace-separated hex field of the current line.
logic [127:0] tok [0:127];
integer ntok;
integer fd;
string  line;
integer fails;
integer total_checks;

function automatic logic [127:0] hexval(input string s);
  logic [127:0] r; byte c; integer i;
  r = 0;
  for (i = 0; i < s.len(); i++) begin
    c = s.getc(i);
    r = r << 4;
    if (c >= "0" && c <= "9") r = r | (c - "0");
    else if (c >= "a" && c <= "f") r = r | (c - "a" + 10);
    else if (c >= "A" && c <= "F") r = r | (c - "A" + 10);
  end
  return r;
endfunction

task automatic split_line(input string l);
  integer i, st; byte c;
  ntok = 0; st = -1;
  for (i = 0; i <= l.len(); i++) begin
    c = (i < l.len()) ? l.getc(i) : " ";
    if (c == " " || c == "\n" || c == "\r" || c == "\t") begin
      if (st >= 0) begin tok[ntok] = hexval(l.substr(st, i - 1)); ntok++; st = -1; end
    end else if (st < 0) st = i;
  end
endtask

task automatic fail(input string what, input integer edge_no, input [127:0] exp, input [127:0] got);
  fails++;
  if (fails <= 20) $display("FAIL %s: %s edge %0d expected %h got %h", curfile, what, edge_no, exp, got);
endtask
