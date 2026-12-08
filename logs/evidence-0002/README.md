Rerun after Beru's review of #14 (async-reset check in C2, generator exit code checked, gen.py clears its output dir,
AT2 leaving-label assert). Against rtl/datapath/ips_cell.v from main 2d00dba and rtl/control/*.v, rtl/top.v, rtl/files.f from zura/chip-systolic-6 (unmerged when run).
Result: 6/6 PASS. Mutants: `always @(posedge clk or posedge rst)` in ips_cell -> FAIL ips_cell; gen.py exiting 3 -> FAIL sa_linear.
