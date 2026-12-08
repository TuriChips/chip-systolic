# Blocks: Systolic arrays (Chip #6)

Owner: Igris (Architect) · Spec: `docs/spec.md` · Status: **v1, in review** with the spec (chip-systolic#1).

The pins in spec §2 are normative for tests. So are the **instance and register names** below: the testbenches read every cell's RA, RB and RC at every pulse (spec §8, §9 AT1/AT2) through hierarchical references, so these names are a contract too. Nobody renames them without a PR that Titus and Beru review.

**Clocking for every block** (spec §4, D3): one clock, `clk`, rising edge. Synchronous active-high `rst`. No other clock, enable or state anywhere in the chip.

## 1. Block list

| Block | File | Owner | Holds |
|-------|------|-------|-------|
| `ips_cell` | rtl/datapath/ips_cell.v | Ada | RA (8), RB (8), RC (16): the inner product step processor (spec §4.1) |
| `sa_linear` | rtl/control/sa_linear.v | Zura | nothing of its own: W cells and their wiring (spec §2.1, §6) |
| `sa_hex` | rtl/control/sa_hex.v | Zura | nothing of its own: W1 × W2 cells and their wiring (spec §2.2, §7) |
| `systolic` | rtl/top.v | Zura | nothing: `sa_linear #(4)` and `sa_hex #(4,4)` side by side (spec §2.3) |
| file list | rtl/files.f | Zura | `rtl/datapath/ips_cell.v`, `rtl/control/sa_linear.v`, `rtl/control/sa_hex.v`, `rtl/top.v`, in that order |

"Control" is a misnomer here: KL's arrays have no control logic (KL p.27). Zura's side is the array structure, meaning the interconnect, the boundary lanes and the top. Ada's side is the arithmetic.

## 2. `ips_cell` (Ada)

```verilog
module ips_cell (
  input  wire              clk,
  input  wire              rst,
  input  wire signed [7:0]  a_in,
  input  wire signed [7:0]  b_in,
  input  wire signed [15:0] c_in,
  output wire signed [7:0]  a_out,   // = ra
  output wire signed [7:0]  b_out,   // = rb
  output wire signed [15:0] c_out    // = rc
);
  reg signed [7:0]  ra;   // names are a contract (tests read them)
  reg signed [7:0]  rb;
  reg signed [15:0] rc;
```
Behaviour, exactly spec §4.1 and §5: on `posedge clk`, if `rst` then `ra`, `rb`, `rc` ← 0, else `ra` ← `a_in`, `rb` ← `b_in`, `rc` ← `c_in` + `a_in`·`b_in` (signed 8 × 8 → 16, sum truncated to 16 bits). The product and the add are combinational from the **inputs**, not from `ra`/`rb`. That is how the new RC holds the sum in the same pulse the operands arrive (spec §4.1, KL Fig 3-3 pulse 2). The outputs are the registers, with no logic after them.

Mind Verilog's signedness rules: every operand in the expression must be signed and the product 16 bits wide. Mixing in one unsigned operand silently makes the whole expression unsigned. Ada chooses the multiplier structure (behavioural `*` is fine). Leo reports what Yosys makes of it.

## 3. `sa_linear #(parameter W = 4)` (Zura)

Ports: spec §2.1. Instances, **1-based** to match KL's numbering:
```verilog
genvar k;
for (k = 1; k <= W; k = k + 1) begin : g_cell
  ips_cell u_cell ( ... );
end
```
Cell k's registers are `g_cell[k].u_cell.ra`, `.rb`, `.rc`.

| Cell k input | Source |
|--------------|--------|
| `a_in` | `a_in[8k-1 : 8k-8]` |
| `b_in` | k = 1: `x_in`. Otherwise cell k−1's `b_out` |
| `c_in` | k = W: `y_in`. Otherwise cell k+1's `c_out` |

`y_out` = cell 1's `c_out`. `x_out` = cell W's `b_out`. Every cell's `a_out` is left unconnected. W = 1 must work: one cell gets both `x_in` and `y_in`.

## 4. `sa_hex #(parameter W1 = 4, parameter W2 = 4)` (Zura)

Ports: spec §2.2, with `NC = W1 + W2 − 1` c lanes. Instances:
```verilog
genvar u, v;
for (u = 0; u < W1; u = u + 1) begin : g_u
  for (v = 0; v < W2; v = v + 1) begin : g_v
    ips_cell u_cell ( ... );
  end
end
```
Cell (u, v)'s registers are `g_u[u].g_v[v].u_cell.ra`, `.rb`, `.rc`.

| Cell (u, v) input | Source |
|-------------------|--------|
| `a_in` | v = 0: `a_in` lane u. Otherwise cell (u, v−1)'s `a_out` |
| `b_in` | u = 0: `b_in` lane v. Otherwise cell (u−1, v)'s `b_out` |
| `c_in` | u < W1−1 and v < W2−1: cell (u+1, v+1)'s `c_out`. Otherwise (u = W1−1 or v = W2−1, an entry cell): `c_in` lane m = u − v + W2 − 1 |

| Output | Source |
|--------|--------|
| `c_out` lane m, e = m − (W2−1) | the exit cell (max(0, e), max(0, −e))'s `c_out` |
| `a_out` lane u | cell (u, W2−1)'s `a_out` |
| `b_out` lane v | cell (W1−1, v)'s `b_out` |

Check: each lane m has exactly one entry cell and one exit cell, the entry cells are exactly the cells with u = W1−1 or v = W2−1, and the exit cells exactly those with u = 0 or v = 0. For example, the bottom cell (W1−1, W2−1) is the entry cell of lane m = W1−1 (e = W1 − W2). A 1 × 1 array has one lane, whose entry and exit are the same cell.

## 5. `systolic` (Zura)

Spec §2.3: instance `u_mv` of `sa_linear #(.W(4))` and `u_mm` of `sa_hex #(.W1(4), .W2(4))`, ports renamed with the `mv_`/`mm_` prefixes, sharing `clk` and `rst`. So the registers in the die are `u_mv.g_cell[k].u_cell.r*` and `u_mm.g_u[u].g_v[v].u_cell.r*`.

## 6. Who tests what (rule 3)
- `ips_cell`: Titus (C1, C2). Beru's R1 covers it again inside the arrays.
- `sa_linear`, `sa_hex`, `systolic`: Titus (L1–L4, H1–H4, S1, AT1–AT4), Beru (R1). Leo synthesises. Homer runs the demo.
- Zura and Ada review each other's RTL PRs only for the contract above. Tests come from verification.
