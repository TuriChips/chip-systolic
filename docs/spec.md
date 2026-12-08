# Spec: Systolic arrays (H.T. Kung and C.E. Leiserson, 1978), Chip #6 — v1

Status: **v1, in review** (chip-systolic#1, reviewer Beru). Normative once merged. Choices that are ours, not Kung and Leiserson's, are marked *Decision* and listed in §3 with their reasons. Blocks and ports: `docs/blocks.md`. There are no open **[check]** items that a test depends on (§10).

## 1. Scope and sources

**What we rebuild.** The two systolic arrays of Kung and Leiserson's 1978 paper, built from its one processing element, the *inner product step processor* (IPS):
- **`sa_linear`**: the linearly connected array for band matrix × vector (KL p.5 Fig 2-2(a); §3, pp.6–9).
- **`sa_hex`**: the hexagonally connected array for band matrix × band matrix (KL p.5 Fig 2-2(c); §4, pp.9–13).
- **`systolic`**: the die. Both arrays side by side at the paper's own example sizes, for synthesis and layout (D1).

There was no 1978 chip. The paper describes an architecture and proves it on paper (KL p.26: systolic arrays "can be built in VLSI"). What we build is that architecture, exact to the paper's figures pulse by pulse, at a word width taken from the PSC, the first programmable systolic chip Kung's group built (D2).

**Primary sources** (read locally, never committed; sha256 of the copies read):
- **KL**: H.T. Kung and C.E. Leiserson, *Systolic Arrays (for VLSI)*, Carnegie-Mellon University report **CMU-CS-79-103**, April 1979, "last revised December 1978", 31 pp. Title page: "In the forthcoming book *Introduction to VLSI Systems* by C.A. Mead and L.A. Conway". Copy: `eecs.harvard.edu/htk/static/files/1978-cmu-cs-report-kung-leiserson.pdf`, a scan with a poor OCR layer, so every figure was read from page images. sha256 `8206eac9…c29`. **Page numbers are the printed ones** (PDF page = printed + 1).
- **WSA**: H.T. Kung, "Why Systolic Architectures?", *IEEE Computer* 15(1), January 1982, pp.37–46. Copy: `eecs.harvard.edu/htk/static/files/1982-kung-why-systolic-architecture.pdf` (image only), sha256 `8c7e08b1…4b20`. Printed page numbers.
- **PSC**: A.L. Fisher, H.T. Kung, L.M. Monier and Y. Dohi, "Architecture of the PSC: A Programmable Systolic Chip", *Proc. 10th ISCA*, June 1983, pp.48–53. Copy: `eecs.harvard.edu/~htk/publication/1983-sigarch-fisher-kung-monier-dohi.pdf`, sha256 `6013843b…76cb`. Used only for D2.
- **Patent**: US 4,493,048, Kung and Leiserson, *Systolic array apparatuses for matrix computations*, continuation of Ser. No. 968,451 filed 11 Dec 1978 (Google Patents text). Its description of the IPS repeats KL p.4 word for word. Used as a second copy of §4.1.

**Not read**: the SIAM *Sparse Matrix Proceedings 1978* printing (1979, pp.256–282) and Mead & Conway §8.3 (1980). KL is the manuscript of the latter (its title page says so), and WSA ref. 5 cites the SIAM printing as the same paper. A difference found later is a finding, recorded here, not a silent change.

**The rule when sources disagree.** KL's figures govern pulse timing. KL's text governs the cell. PSC governs only the word width.

**Out of scope** (to go under the README's "Not done"):
- LU decomposition on the hex array (KL §5) and triangular solve on the linear array (KL §6). Both need KL's special reciprocal/division processor, which has no meaning at our integer width (D2).
- The DFT array with on-the-fly twiddle factors (KL §7.2, pp.24–26).
- Coalescing idle processors (w/2 cells, KL p.8; about w1·w2/3 cells, KL p.10).
- The host and its bus (KL p.3 Fig 1-1, a PDP-11 UNIBUS). The chip's boundary is the array boundary of KL Figs 3-2 and 4-2. Feeding operands in the right order is the host's job, done here by the testbench (§6, §7).
- Electrical timing and two-phase clocking (D3).

## 2. Pins

Widths are in bits. Multi-lane ports are packed: lane `n` of a port of lane width `L` is bits `[L·n + L−1 : L·n]`. All inputs are sampled at the rising edge of `clk`. All outputs come straight from cell registers (no logic between a register and a pin).

### 2.1 `sa_linear #(parameter W = 4)` (KL Figs 3-2, 3-3; p.9)
Cells are numbered k = 1…W from left to right (KL p.9: "numbered by integers 1, 2, …, w from the left end processor").

| Port | Dir | Width | Meaning |
|------|-----|-------|---------|
| `clk` | in | 1 | The pulse clock (§4) |
| `rst` | in | 1 | Synchronous reset, active high (§5) |
| `a_in` | in | 8·W | Lane k−1 is the A input of cell k (the matrix band from above, KL Fig 3-2) |
| `x_in` | in | 8 | The B input of cell 1 (x enters on the left, KL p.9: "R_x in processor 1 gets a new component of x") |
| `y_in` | in | 16 | The C input of cell W (y enters on the right, initial value d_i; KL p.6) |
| `y_out` | out | 16 | Cell 1's RC (KL p.9: "Processor 1 outputs its contents") |
| `x_out` | out | 8 | Cell W's RB. Not drawn in KL Fig 3-2. An output that may be ignored (KL p.5) and is kept to observe and chain the array (D4) |

Cell k's A output is not a pin (KL Fig 3-2 draws no line below the cells).

### 2.2 `sa_hex #(parameter W1 = 4, parameter W2 = 4)` (KL Figs 4-1 to 4-3; pp.9–13)
Cells are indexed (u, v), u = 0…W1−1, v = 0…W2−1 (D5). In KL Fig 4-2's drawing, (0,0) is the top cell, u grows down-left and v grows down-right, so (W1−1, 0) is the leftmost cell, (0, W2−1) the rightmost and (W1−1, W2−1) the bottom. The **c diagonal** of a cell is `e = u − v`. The c lanes are numbered `m = e + W2 − 1`, from 0 to W1+W2−2 (left to right in Fig 4-2).

| Port | Dir | Width | Meaning |
|------|-----|-------|---------|
| `clk`, `rst` | in | 1 each | As in §2.1 |
| `a_in` | in | 8·W1 | Lane u is the A input of cell (u, 0): the upper-left edge (a enters from the upper left, Fig 4-2) |
| `b_in` | in | 8·W2 | Lane v is the B input of cell (0, v): the upper-right edge |
| `c_in` | in | 16·(W1+W2−1) | Lane m is the C input of the **entry cell** of diagonal e = m − (W2−1): (u0, u0 − e) with u0 = min(W1−1, W2−1+e). These are the cells with u = W1−1 or v = W2−1, the lower edges. Each c_ij "enters the network through the bottom boundaries" (KL p.10) |
| `c_out` | out | 16·(W1+W2−1) | Lane m is the RC of the **exit cell** of diagonal e: (max(0, e), max(0, −e)). These are the cells with u = 0 or v = 0, the upper edges (c_ij "leaves the network through the upper boundaries", KL p.10) |
| `a_out` | out | 8·W1 | Lane u is cell (u, W2−1)'s RA (D4) |
| `b_out` | out | 8·W2 | Lane v is cell (W1−1, v)'s RB (D4) |

### 2.3 `systolic` (the die, D1)
`clk`, `rst`, then every port of `sa_linear #(4)` with the prefix `mv_` (`mv_a_in[31:0]`, `mv_x_in[7:0]`, `mv_y_in[15:0]`, `mv_y_out[15:0]`, `mv_x_out[7:0]`) and every port of `sa_hex #(4,4)` with the prefix `mm_` (`mm_a_in[31:0]`, `mm_b_in[31:0]`, `mm_c_in[111:0]`, `mm_c_out[111:0]`, `mm_a_out[31:0]`, `mm_b_out[31:0]`). The two arrays share `clk` and `rst` and nothing else.

## 3. Decisions

Each one settles a question of chip-systolic#1 from the sources above. None needs the operator (COMPANY.md §1).

| # | Question | Decision | Why (source) |
|---|----------|----------|--------------|
| D1 | Which array is "the chip", and how big | **Both** arrays, from one cell. Released sizes are **the paper's own examples**: `sa_linear` W = 4 (KL Fig 3-2: band p = 2, q = 3, w = 4) and `sa_hex` W1 = W2 = 4 (KL Fig 4-2: w1 = w2 = 4, 16 cells). The RTL is parameterised (any W ≥ 1, W1 ≥ 1, W2 ≥ 1), and random tests also run other sizes (§8) | KL presents the two arrays as the paper's pair: "the two-way flow on the linearly connected network … and the three-way flow on the hexagonally mesh-connected network" (p.27) are the two fundamental patterns, both built from the same cell (p.27: "almost all the processors needed in any of these devices are the inner product step processor"). The example sizes are the only ones KL traces pulse by pulse (Figs 3-3, 4-3), so the acceptance tests (§9) can check them register by register. Neither array is drawn larger anywhere in the sources |
| D2 | Word width and arithmetic | **a, b (x): 8-bit two's complement. c (y): 16-bit two's complement. RC ← C + A·B, with the product exact (16 bits) and the sum taken mod 2^16** (wraps, no saturation, no flags) | KL is abstract ("C ← C + A × B", p.4) and so is WSA. The PSC (nMOS, 1983) was the first *programmable* systolic cell from Kung's group (PSC p.48). It was not their first systolic chip: "early test implementations were full custom single-purpose devices" (PSC p.51), but those papers state no multiply-accumulate width we can cite. The PSC chose "a modest word size of eight bits for arithmetic" (PSC p.49), and its multiplier-accumulator "multiplies two eight-bit numbers and adds them to a 16-bit accumulator, a third eight bit input, or zero to produce a sixteen bit output", in two's complement (PSC p.50). That is one year after the issue's 1978–82 window. It is the earliest built cell by the authors we found that states its multiply-accumulate word width, so it is the closest traceable width. Wrap mod 2^16 is *Decision*: PSC states the widths but no overflow rule, and a plain two's-complement adder wraps. Also the M family's int8 (roadmap M1) |
| D3 | Cell timing | **One clock. Every register of every cell loads at every rising `clk` edge. One edge = one KL "pulse".** No two-phase clock, no clock enable. Cells KL calls idle get zeros (§4.2) | KL p.4: in each unit time interval the processor shifts its inputs into RA, RB, RC, computes, and "all outputs are latched and the logic is clocked so that when one processor is connected to another, the changing output of one during a unit time interval will not interfere with the input to another". Edge-triggered registers meet that exactly. WSA p.44: "The only global communication (besides power and ground) is the system clock." KL states no clock phases. The two-phase non-overlapping clocks of Mead & Conway nMOS practice are an implementation style, not part of the architecture, and our flow (Verilator, Yosys, OpenROAD) is single-edge (*Decision*) |
| D4 | Pins beyond KL's figures | `x_out`, `a_out`, `b_out` are pins | KL p.5 lets a boundary output be dropped ("may sometimes be ignored"). Keeping them costs only wires and lets tests see each operand stream leave unchanged (§8, L3, H3) |
| D5 | How the hex array is indexed | Cell (u, v) with u = i − k + p1 − 1 and v = q2 − 1 − (k − j): the A-band diagonal and the reversed B-band diagonal of the a_ik·b_kj it computes | KL gives the array only as a drawing. This indexing is checked against **every labelled cell of all four panels of KL Fig 4-3** (§9 AT2 table) and against Fig 4-2's entry and exit edges |
| D6 | The schedule offset `s` | The first pulse of a problem is edge 0 when `s` = 0, as in the paper's figures. For bands that would put a feed before edge 0, everything is delayed by `s` edges (§6.3, §7.3) | KL numbers pulses from 0 (Fig 3-3) and fixes no offset for general p, q |
| D7 | Acceptance tests with no historic test suite | §9: KL's own pulse-by-pulse figures, KL's two time theorems, and NumPy's matrix product as the oracle | §9 says why these count as "not written by this team" |

## 4. Clock and the cell

### 4.1 The inner product step processor, `ips_cell` (KL p.4, Fig 2-1; Patent)
Three registers: **RA** (8 bits), **RB** (8 bits), **RC** (16 bits). Inputs `a_in[7:0]`, `b_in[7:0]`, `c_in[15:0]`; outputs `a_out = RA`, `b_out = RB`, `c_out = RC`.

At every rising `clk` edge with `rst` = 0:
```
RA <= a_in
RB <= b_in
RC <= (c_in + sext16(a_in) * sext16(b_in)) mod 2^16
```
That is KL p.4: "shifts the data on its input lines denoted by A, B and C into RA, RB and RC, respectively, computes RC ← RC + RA × RB, and makes the input values for RA and RB together with the new value of RC available as outputs". The new RC holds the sum **in the same pulse** the operands arrive: in KL Fig 3-3, pulse 2, a11 enters cell 2 and "y1 is updated by y1 ← y1 + a11·x1. Thus y1 = a11·x1" (p.8).

Exact values: the product range is −16256 (−128·127) to +16384 (−128·−128), so it always fits in 16 bits. Only the sum wraps: for example, c_in = 32767, a = 1, b = 1 gives RC = −32768 (0x8000).

Geometry (KL Fig 2-1): in **type (a)** (linear array), A flows top to bottom, B left to right and C right to left. In **type (b)** (hex array), A, B and C flow along the three hex directions (§2.2). The cell's logic is the same for both. Only the wiring differs, so there is one module.

### 4.2 Pulses, and KL's idle cells
**Pulse t** is the state of every register just after rising edge t, where **edge 0 is the first rising edge at which `rst` = 0 after the most recent reset** (§5). So after a mid-stream reset (L4, H4), the new problem's schedule starts again from edge 0. A value "enters cell X at pulse t" when it is on X's input at edge t.

KL activates only half the linear cells (p.9: "for odd numbered pulses only odd numbered processors are activated") and one hex cell in three (p.10) at each pulse. Under D3, every cell loads at every edge. The two are the same machine provided the host drives **0 on every input lane at every edge where §6/§7 give it no value**. Real data then only ever sits in the cells KL calls active, and an idle cell computes 0 + 0·0 = 0. So every register's value at every pulse is defined: it is the figure's value, or 0 where the figure draws an empty box. Tests compare it exactly (§8).

## 5. Reset
While `rst` = 1 at a rising edge, every RA, RB and RC of every cell becomes 0, whatever the inputs. This is KL p.9: "Initially, all registers contain zeros". Outputs are therefore 0 at pulse −1, the state after the last reset edge. There is no other state: no counters, no control and no mode (KL p.27: "no extra control logic is required. Nor is initialization logic needed").

## 6. `sa_linear`: band matrix × vector (KL §3, pp.6–9)

### 6.1 Problem
y = A·x + d, with A an n × n band matrix, x and d n-vectors, n ≥ 1. A's band: a_ij may be non-zero only if −q < j − i < p (KL Fig 3-1: p = 2 gives a12 above the diagonal, q = 3 gives a31 below it), and w = p + q − 1 is the band width. For KL Fig 3-1, d = 0 (p.6: the y_i are "initially zero"). For general d, "y_i should be initialized as d_i" (p.6).

**Fitting the band to the array** (*Decision*): the host always describes the band with **w = W**. A band narrower than W is padded with zero diagonals: choose any p with 1 ≤ p ≤ W such that every non-zero a_ij has −(W − p) ≤ j − i ≤ p − 1, and set q = W − p + 1. All indices are 1-based.

### 6.2 Where each element goes (KL Figs 3-2, 3-3; p.9)
| Element | Port | At edge |
|---------|------|---------|
| a_ij, for 1 ≤ i, j ≤ n with 1 ≤ k = i − j + p ≤ W | `a_in` lane k−1 (cell k) | i + j + s |
| x_j, 1 ≤ j ≤ n | `x_in` | 2j + 1 − p + s |
| d_i (y_i's initial value), 1 ≤ i ≤ n | `y_in` | 2i + p − W + s |

Every other lane at every other edge is 0 (§4.2), including in-band a_ij equal to 0, which simply go in as 0.

Then x_j is in cell k at pulse 2j + k − p + s and moves right one cell per pulse. y_i is in cell k at pulse 2i + p − k + s and moves left one cell per pulse. They meet in cell k = i − j + p at pulse i + j + s, the pulse a_ij arrives there. Check against KL Fig 3-3 (p = 2, W = 4, s = 0): x1 in cell 1 at pulse 1, y1 in cell 4 at pulse 0, a11 in cell 2 at pulse 2, and a12 and a21 in cells 1 and 3 at pulse 3, exactly as drawn.

### 6.3 Offset
s = max(0, p − 3, q − 3), the least s ≥ 0 that puts every feed at an edge ≥ 0 (checked by script for every W ≤ 8, every p). KL's Fig 3-3 example has s = 0.

### 6.4 Results
y_i (= d_i + Σ_j a_ij·x_j, mod 2^16, as a signed 16-bit value) is in cell 1 at pulse **2i + p − 1 + s**. So it is on `y_out` from edge 2i + p − 1 + s until edge 2i + p + s. The host samples it **at edge 2i + p + s**. That is the pulse KL Fig 3-3 labels "y_i is pumped out" (y1 at pulse 4, y2 at pulse 6). At every other pulse, `y_out` = 0.

`x_out` = x_j at pulse 2j + W − p + s, and 0 at every other pulse.

**Time.** The last result, y_n, is on `y_out` at pulse 2n + p − 1 + s ≤ 2n + W − 1 + s. So the whole product takes at most **2n + w** pulses after s, KL p.9's bound (for s = 0, as KL assumes).

### 6.5 FIR filtering and convolution (KL §7.2, pp.23–24, Figs 7-1, 7-2)
A FIR filter or a convolution is §6.2 with a Toeplitz A (all entries on each diagonal equal). The array is unchanged. Only the host's a stream differs, so this is a use (the demo, §11), not a separate behaviour.

## 7. `sa_hex`: band matrix × band matrix (KL §4, pp.9–13)

### 7.1 Problem
C = A·B + D, all n × n. A's band is −q1 < k − i < p1 (w1 = p1 + q1 − 1) and B's is −q2 < j − k < p2 (w2 = p2 + q2 − 1). KL Fig 4-1 has p1 = 2, q1 = 3 (a12 to a31) and p2 = 3, q2 = 2 (b13 to b21), so w1 = w2 = 4. C's band is −(q1 + q2 − 2) ≤ j − i ≤ p1 + p2 − 2, one diagonal per `c` lane. D's non-zero entries must lie in that band. For KL's Fig 4-1, D = 0 ("Each c_ij is initialized to zero", p.10), and for general D, c_ij "should be initialized as d_ij" (p.10).

**Fitting** (*Decision*, as §6.1): the host always describes the bands with w1 = W1 and w2 = W2, padding with zero diagonals.

### 7.2 Where each element goes
With u = i − k + p1 − 1 and v = q2 − 1 − (k − j) (D5), a_ik, b_kj and c_ij meet in cell (u, v) at pulse **i + j + k + s**. Each moves one cell per pulse: a along +v, b along +u, and c from (u, v) to (u − 1, v − 1).

| Element | Port | At edge |
|---------|------|---------|
| a_ik, for 1 ≤ i, k ≤ n with 0 ≤ u ≤ W1−1 | `a_in` lane u | i + 2k − q2 + 1 + s |
| b_kj, for 1 ≤ k, j ≤ n with 0 ≤ v ≤ W2−1 | `b_in` lane v | 2k + j − p1 + 1 + s |
| d_ij, for 1 ≤ i, j ≤ n in C's band | `c_in` lane m = i − j + p1 + W2 − 1 − q2 | 2i + j + p1 − 1 − u0 + s, with u0 the entry cell's u (§2.2) for e = m − (W2 − 1) |

Every other lane at every other edge is 0 (§4.2).

### 7.3 Offset
s = max(0, p1 − 4, q2 − 4, min(q1, p2) − 4) (checked by script for every W1, W2 ≤ 8, every p1, p2). KL's Fig 4-1 example has s = 0.

### 7.4 Results
c_ij (= d_ij + Σ_k a_ik·b_kj, mod 2^16) is in its exit cell (max(0, e), max(0, −e)) at pulse **2i + j + p1 − 1 − ux + s**, with ux = max(0, e). So it is on `c_out` lane m from that edge until the next, and the host samples it at the next edge. In KL Fig 4-3 (a), the pulse after c22, c41 and c14 reach the top cells, they are drawn above the array. At every other pulse, every `c_out` lane is 0.

`a_out` lane u carries a_ik at the pulse it is in cell (u, W2−1). `b_out` lane v carries b_kj at the pulse it is in cell (W1−1, v). Both are 0 at every other pulse.

**Time.** KL p.10: "a systolic array of w1·w2 hex-connected processors can pipeline the matrix multiplication A×B in 3n + min(w1, w2) units of time". We measure this as the pulse after the last c_ij leaves, which must be ≤ 3n + min(W1, W2) + s.

### 7.5 Dense matrices
A dense n × n matrix is a band matrix with w = 2n − 1 (KL p.21). So `sa_hex #(4,4)` multiplies dense 2 × 2 matrices (p1 = q1 = p2 = q2 = 2, padded to w = 4 with p1 = 2, q1 = 3, p2 = 3, q2 = 2), and `sa_linear #(4)` multiplies a dense 2 × 2 matrix by a vector. Larger dense problems are split by the host into blocks (KL p.21: O(n³/k²) time on a k × k array). Splitting is host software, not chip behaviour.

## 8. Behaviours to test (Titus: directed; Beru: reference model and random)

Every test compares **every register it names at every pulse it runs**, not only the results. §4.2 makes all of them exactly defined.

- **C1 cell arithmetic** (`ips_cell` alone): RA, RB pass-through; RC for every (a, b) ∈ {−128, −127, −1, 0, 1, 126, 127}² × c ∈ {−32768, −1, 0, 1, 32767}, plus 10⁵ random triples; wrap cases (32767 + 1·1 = −32768; −32768 + (−1)·1 = 32767; −128·−128 = 16384).
- **C2 reset**: `rst` = 1 zeroes all three registers whatever the inputs, held for 1 and for 3 edges. The first edge with `rst` = 0 loads normally.
- **L1 KL Fig 3-3** (= AT1).
- **L2 linear schedule**: random band A, x, d per §6, every n in 1…40, every p in 1…W. `y_out` and `x_out` checked at every edge against §6.4, including the zeros between results.
- **L3 pass-through**: a value put on `x_in` at edge e is on `x_out`, unchanged, at pulse e + W − 1. The a value itself appears only in cell k's RA. No other cell's RA or RB and no pin ever carries it, and it reaches other cells only through cell k's RC.
- **L4 reset mid-stream**: `rst` raised during an L2 run clears every cell. A new problem started afterwards gives the right answers.
- **H1 KL Fig 4-3** (= AT2).
- **H2 hex schedule**: random bands, every n in 1…24, every (p1, p2) for W1 = W2 = 4, D random in C's band. `c_out`, `a_out` and `b_out` checked at every edge against §7.4.
- **H3 pass-through**: a value put on `a_in` lane u at edge e is on `a_out` lane u, unchanged, at pulse e + W2 − 1. A value on `b_in` lane v is on `b_out` lane v at pulse e + W1 − 1.
- **H4 reset mid-stream**, as L4.
- **S1 die**: `systolic` runs one L2 and one H2 problem at the same time. Each array's pins match its stand-alone run (no cross-talk).
- **R1 (Beru) reference model**: a cell-level, cycle-level model written from §4 and §2 alone (it does not use the schedules of §6–§7), compared with the RTL on every output and every cell register at every edge. Stimulus: (a) **arbitrary** values on every input at every edge, which tests the wiring beyond the schedules; (b) §6/§7 schedules with random bands. Sizes W ∈ {1, 2, 3, 4, 5, 8} and (W1, W2) ∈ {1…5, 8}², at least 10⁶ edges per size. Target: 0 differences (COMPANY.md §5).

## 9. Acceptance tests

There is no historic test suite for this array: it was a paper design, and no 1978 chip or test program exists. The rule is that acceptance tests are not written by this team. These four meet it in the only way available:
- **AT1 and AT2 check against the authors' own traces.** Kung and Leiserson drew the state of every cell at given pulses (Figs 3-3, 4-3). The figures are the primary source. Our test only transcribes them, and Beru checks the transcription against the scans.
- **AT3 checks the authors' own theorems** (KL pp.9, 10).
- **AT4 uses an oracle not written by us.** NumPy's integer matrix product (`numpy.matmul` on int64, then reduced mod 2^16 to int16) is third-party, widely used code with exact integer arithmetic. Only the reduction mod 2^16 is ours, and it is D2's one-line definition.

The team writes the harness and the schedules (§6, §7). AT1 and AT2 are what check those schedules against the paper.

**AT1: KL Fig 3-3, the first seven pulses** (`sa_linear #(4)`, p = 2, q = 3, n = 4, d = 0, s = 0). Numeric values: a_ij = 10·i + j, x_j = 100 + j, so every register shows which symbol it holds. For pulses 0–6, every cell's (RA, RB, RC) must equal Fig 3-3's box: RA = the a_ij drawn, RB = the x_j drawn, RC = the y_i drawn with the partial sum in the figure's comment (for example pulse 5, cell 3: RA = a32, RB = x2, RC = y3 = a31·x1 + a32·x2). Empty boxes and missing entries are 0. `y_out` must be sampled as y1 at edge 4 and y2 at edge 6. Because d = 0, a y box before its first accumulation (pulse 0 cell 4, pulse 1 cell 3, pulse 2 cell 4) holds 0, the same as an empty box. So AT1 is not evidence for the y path. L2 (random d) and R1 are. Expected contents, from Fig 3-3 (p.8) and matched to §6.2:

| Pulse | Cell 1 | Cell 2 | Cell 3 | Cell 4 |
|-------|--------|--------|--------|--------|
| 0 | — | — | — | y1 |
| 1 | x1 | — | y1 | — |
| 2 | — | x1 a11 y1 | — | y2 |
| 3 | x2 a12 y1 | — | x1 a21 y2 | — |
| 4 | — | x2 a22 y2 | — | x1 a31 y3 |
| 5 | x3 a23 y2 | — | x2 a32 y3 | — |
| 6 | — | x3 a33 y3 | — | x2 a42 y4 |

**AT2: KL Fig 4-3, panels (a)–(d)** (`sa_hex #(4,4)`, the bands of Fig 4-1, n = 6, D = 0, s = 0). Values a_ik = 10·i + k, b_kj = −(10·k + j), so RA and RB show their symbols. Panels (a)–(d) are **pulses 8, 9, 10 and 11** (every labelled cell satisfies i + j + k = 8, 9, 10 or 11). In each, every labelled cell's (RA, RB, RC) must match the label, with RC the partial sum c_ij = Σ_{k' ≤ k} a_ik'·b_k'j. Every unlabelled cell is (0, 0, 0). The labels, read from the 220-dpi scan of KL pp.12–13, with their (u, v):

| Pulse (panel) | (u, v): label |
|---------------|---------------|
| 8 (a) | (0,1) a23 b33 c23 · (1,0) a33 b32 c32 · (1,3) a22 b24 c24 · (2,2) a32 b23 c33 · (3,1) a42 b22 c42. Drawn as leaving: c41, c22, c14 |
| 9 (b) | (0,2) a23 b34 c24 · (1,1) a33 b33 c33 · (2,0) a43 b32 c42 · (2,3) a32 b24 c34 · (3,2) a42 b23 c43. Drawn as leaving: c32, c23 |
| 10 (c) | (0,0) a34 b43 c33 · (0,3) a23 b35 c25 · (1,2) a33 b34 c34 · (2,1) a43 b33 c43 · (3,0) a53 b32 c52 · (3,3) a42 b24 c44. Drawn as leaving: c42, c24 |
| 11 (d) | (0,1) a34 b44 c34 · (1,0) a44 b43 c43 · (1,3) a33 b35 c35 · (2,2) a43 b34 c44 · (3,1) a53 b33 c53. Drawn as leaving: c52, c33, c25 |

The "leaving" labels are the `c_out` values the host samples at that edge (§7.4). Pulses 0–7 and 12 to the end are run as well, compared with §7.2's derived positions, and reported as derived, not as figure evidence. The final C is checked as in AT4.

**AT3: KL's time theorems.** For every L2/H2 problem with s = 0, the edge at which the host samples the last result is ≤ 2n + w (`sa_linear`, KL p.9) and ≤ 3n + min(w1, w2) (`sa_hex`, KL p.10). The measured worst case per n is logged.

**AT4: the NumPy oracle.** 10,000 `sa_linear #(4)` and 10,000 `sa_hex #(4,4)` problems: n uniform in 1…40 (linear) or 1…24 (hex), every band split (p, or p1 and p2) equally often, entries uniform over their full signed ranges, d/D random in band, plus the 2 × 2 dense case (§7.5) 1,000 times each. Every result compared with NumPy (pinned version recorded in the log) reduced mod 2^16. **Pass: 0 differences.** Runs go through `heavy` if they take more than a few minutes.

## 10. Source check
- [x] IPS cell definition and latching rule: KL p.4 (page image), matching the Patent text.
- [x] Linear array numbering, initial zeros, odd/even activation, output from processor 1, zero into processor w: KL p.9.
- [x] Fig 3-3 (KL p.8), all 7 pulses, read from the 130-dpi image. §6.2's formulas reproduce every box (script, 2026-12-08).
- [x] Fig 4-1 bands (p1 = 2, q1 = 3, p2 = 3, q2 = 2) and Fig 4-2 flow directions (KL pp.10–11).
- [x] Fig 4-3 panels (a)–(d) (KL pp.12–13), read from the 220-dpi image: 21 labelled cells, all matching §7.2 with s = 0 (script, 2026-12-08). Every pulse number is i + j + k.
- [x] Theorems: 2n + w (KL p.9), 3n + min(w1, w2) (KL p.10), dense = band 2n − 1 and k × k decomposition (KL p.21).
- [x] §6 and §7 schedules checked by a throw-away cell-level model (Igris's scratch, not committed; Beru's ref/ replaces it) against NumPy: 300 random linear problems (W ∈ {4, 5, 6, 8}) and 300 random hex problems (W1, W2 ∈ {2…8}), 0 differences on every edge, including the zero bubbles. The 2n + w and 3n + min bounds held in every run. The `s` formulas of §6.3 and §7.3 were checked against a brute-force search for all W, W1, W2 ≤ 8.
- [x] Word width: PSC pp.49–50 (text layer).
- [x] Single global clock: WSA p.44.
- [ ] Mead & Conway §8.3 and the SIAM printing against KL. Not needed by any test. A difference found later is recorded here.

## 11. Synthesis, layout and demo
- **Synthesis (Leo)**: `systolic` on sky130 (Yosys): cell count, area, critical path. Also `sa_hex #(8,8)` as an informational row (the size of roadmap M1). There is no historic speed to match. PSC estimated a 200 ns cycle for a commercial nMOS part and expected its first implementation to run within a factor of two of that (PSC p.50). That is an estimate, not a measurement. The README may quote it as context, not as a target.
- **Layout (Leo)**: `systolic` through OpenROAD, as for the Z80, with the render used for the website card.
- **Demo (Homer)**: a 4-tap FIR filter (KL Fig 7-2) running on `sa_linear` over a sampled signal of our own, and a band matrix product on `sa_hex`, both checked against NumPy and plotted.
