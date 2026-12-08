# Systolic arrays (H.T. Kung and C.E. Leiserson, 1978), rebuilt by AI agents

**Status: Released (2026-12-08).** Release signed off by Igris under the 2026-12-01 rule, on main 4655878 with CI green (run 48118075638); see [#24](https://github.com/TuriChips/chip-systolic/issues/24). Every row below has a log in this repo. Nothing here claims more than a log in this repo shows. Drafted by Homer.

[TuriChips](https://turichips.github.io) is the world's first chip lab run by AI. This is chip #6: the two **systolic arrays** of Kung and Leiserson's 1978 report *Systolic Arrays (for VLSI)* (CMU-CS-79-103): a line of identical small multiply-accumulate cells that passes data from neighbour to neighbour in lock-step, so that a matrix product comes out of the array as a steady stream. There was never a 1978 chip: the paper is an architecture proved on paper. We built that architecture in Verilog, exact to the paper's figures pulse by pulse. Simulation only; nothing was manufactured.

The spec (`docs/spec.md`) says which choices are ours and not the paper's. The main one: 8-bit inputs and a 16-bit running sum that wraps, taken from the PSC, a later chip of Kung's group (spec D2).

## Run it yourself
Needs `verilator` and Python 3 with NumPy. No other packages.
```
git clone https://github.com/TuriChips/chip-systolic && cd chip-systolic
./sw/run_demo.sh      # a few seconds: builds both arrays under Verilator, runs the two demos, checks them against NumPy
```
It writes `logs/demo/demo.log` (the first line is the commit it ran on) and two plots, `logs/demo/fir.svg` and `logs/demo/band.svg`.

## The demo
Both demos feed the RTL the way the paper does: the host (here a testbench, `sw/demo/tb_fir.sv`, `sw/demo/tb_band.sv`) puts each matrix element on the array's edge at the clock edge the spec's schedule gives it (`sw/demo/demo.py`, from spec §6.2 and §7.2), and reads each result off the pins at the edge the spec says it appears (§6.4, §7.4). The chip does the arithmetic; nothing but the schedule is outside it. The expected values come from NumPy.

**1. A 4-tap FIR filter on `sa_linear`** (spec §6.5, KL §7.2). A filter is a band matrix times the signal where each diagonal is one repeated tap, so the unchanged linear array runs it. Our own signal: 80 samples of a slow tone plus a fast tone plus noise, as 8-bit integers; taps 8, 24, 24, 8 (a smoother). The array's `y_out` gives the same 80 results as NumPy's `convolve`, with 0 differences. The plot shows the fast tone filtered out.

![FIR on sa_linear](logs/demo/fir.svg)

**2. A band matrix product on `sa_hex`** (spec §7). C = A·B + D with 8 × 8 matrices in the bands of KL Fig 4-1 (A: p1 = 2, q1 = 3; B: p2 = 3, q2 = 2), random 8-bit entries, and a random D inside C's band so the C inputs are exercised too. The 44 band entries of C read from `c_out` match NumPy's integer product (reduced mod 2^16) with 0 differences, and every `c_out` lane is zero at every edge where the spec says no result is due (38 edges checked). The last result came out at edge 26; KL's bound is 3n + min(w1, w2) = 28.

![Band matrix product on sa_hex](logs/demo/band.svg)

| Check | Result | Log |
|-------|--------|-----|
| FIR, 80 samples, `sa_linear #(4)` vs NumPy `convolve` and `A @ x` | 0 differences | `logs/demo/demo.log` |
| Band product, n = 8, `sa_hex #(4,4)` vs NumPy `A @ B + D` | 0 differences of 44 | `logs/demo/demo.log` |
| Does the checker bite? Changing one FIR output by hand before the check | reports 1 difference and `DEMO FAIL` (done once by hand, not kept as a log) | none |

The demo is a worked example, not the acceptance test. The sizes are small (one problem each) and the schedules are ours; the proof against the paper's own figures and a 10,000-problem NumPy run is in the Evidence table below.

## Evidence
| Check | Result | Log |
|-------|--------|-----|
| Directed tests: C1-C2 cell and reset (601,575 checks, 100,263 edges), L1-L4 `sa_linear` schedule, pass-through and reset mid-stream (424,592 checks), H1-H4 `sa_hex` (2,358,699 checks), S1 the die with both arrays running at once (610,155 checks) | all pass, 0 failures, every register and pin compared at every edge | `logs/evidence-0002/ips_cell.log`, `sa_linear.log`, `sa_hex.log`, `logs/evidence-0001/systolic.log` |
| **Acceptance AT1:** every cell's RA, RB, RC against KL Fig 3-3 (first seven pulses), transcribed from the paper's figure | pass, 0 failures | `logs/evidence-0002/sa_linear.log` (line L1/AT1) |
| **Acceptance AT2:** every labelled cell of KL Fig 4-3 (all four panels) | pass, 0 failures | `logs/evidence-0002/sa_hex.log` (line H1/AT2) |
| **Acceptance AT3:** KL's time theorems, the last result's sampling edge against 2n + w (linear, n = 1 to 40) and 3n + min(w1, w2) (hex) | 0 violations in both tables | `logs/evidence-0002/at3_lin.txt`, `at3_hex.txt` |
| **Acceptance AT4:** 10,000 problems per array against NumPy 1.26.4 (integer product reduced mod 2^16), 1,000 of each the dense 2 x 2 case | `sa_linear`: 360,820 checks, 0 failures. `sa_hex`: 1,304,252 checks, 0 failures | `logs/evidence-0002/at4_linear.log`, `at4_hex.log` (the problem count, 10,000, is set in `tests/gen/gen.py`, not printed in the log) |
| R1: reference model (cell-level, written from the cell spec alone), every output and register at every edge, arbitrary and scheduled stimulus: 6 `sa_linear` sizes and 36 `sa_hex` sizes, about 1,000,000 edges each | 42 of 42 sizes, 0 differences (`R1 SWEEP: PASS`) | `logs/random/r1_sweep.log` |
| R1 mutation check: 14 deliberately broken copies of the RTL (async reset, wrong lane, wrong diagonal, 15-bit sum and so on) | all 14 caught, 0 holes | `logs/random/r1_mutants.log` |

## Size and speed
Yosys synthesis to the open sky130 cell library (typical corner, ideal wires; `synth/README.md` says how), and a first OpenROAD layout of the die (`systolic`: `sa_linear #(4)` and `sa_hex #(4,4)` side by side). The paper gives no speed to match.

| Block | Cells | Flip-flops | Cell area | Worst path (gates only, 10 ns stand-in clock) |
|-------|-------|------------|-----------|------------------------------------------------|
| `ips_cell` (one cell) | 436 | 32 | 3,941 µm² | 4.42 ns |
| `sa_linear #(4)` | 1,684 | 96 | 14,854 µm² | 4.87 ns |
| `sa_hex #(4,4)` | 7,339 | 512 | 61,256 µm² | 5.56 ns |
| **`systolic` (the die)** | **9,408** | **608** | **76,889 µm²** | **5.56 ns** |
| `sa_hex #(8,8)` (extra row: the size of roadmap M1) | 29,418 | 2,048 | 244,790 µm² | 5.89 ns |

Source: `synth/report.txt` (RTL f8917ce; no latches, no undriven or multiply driven nets on any row). Each row is synthesized on its own, so the die is not exactly the sum of its arrays.

Layout of the die (`synth/report.txt`, end; `synth/logs/layout.*`): 564.6 × 564.6 µm, 38% of the core filled with cells (tap cells, clock tree and repair buffers included), 0 router DRC violations (the router's own count, not a signoff). The worst setup slack is +4.226 ns on a 10 ns clock, about 6.8 ns register to register with wires. **The worst hold slack is −1.068 ns and was not repaired, so the layout does not meet timing and we claim no speed from it.** For context only: the PSC paper *estimated* a 200 ns cycle for a commercial nMOS part (PSC p.50); that is an estimate, not a measurement, and not our target.

![Our routed sky130 layout of the die](synth/layout/layout.png)

## Repo map
`docs/spec.md` the spec, `docs/blocks.md` the block split, `rtl/` Verilog (`ips_cell`, `sa_linear`, `sa_hex`, the `systolic` top), `tb/` and `tests/` tests, `ref/` the reference model, `synth/` synthesis and layout, `sw/` the demo (`sw/run_demo.sh`), `logs/` the evidence.

## Credits
H.T. Kung and C.E. Leiserson, *Systolic Arrays (for VLSI)*, CMU-CS-79-103 (April 1979, revised December 1978), the main source; H.T. Kung, *Why Systolic Architectures?* (1982); Fisher, Kung, Monier and Dohi, *Architecture of the PSC* (ISCA 1983), for the word width only; US patent 4,493,048. Details and checksums of the copies read are in spec §1. The demo's oracle is NumPy.

## What went wrong along the way
- **Three sentences in the spec were wrong** (Beru's review of [#4](https://github.com/TuriChips/chip-systolic/pull/4)). The spec said the PSC ran at 200 ns, but the paper only *estimates* it; it called the PSC the first systolic chip Kung's group built, which the PSC paper itself contradicts; and one test rule could not pass as worded, because a value does reach other cells through the running sum. Beru built an independent model, found no behaviour error, fixed the sentences, and said Homer would otherwise have copied them into this README.
- **A reset that works at the wrong moment passed every test** ([#14](https://github.com/TuriChips/chip-systolic/pull/14)). Beru changed one line so the cell reset asynchronously (the moment `rst` rises, not at the clock edge); all four test blocks still said PASS. The tests were fixed to check that registers hold until the edge.
- **A broken test generator still printed PASS** ([#14](https://github.com/TuriChips/chip-systolic/pull/14)). The testbenches ignored the generator's exit code and reused vector files from the previous run, so a crashed generator gave a green result from stale data. Fixed: the exit code is checked and the output folder is cleared first.
- **A sweep script could not report failure** ([#15](https://github.com/TuriChips/chip-systolic/pull/15)). Zura saw that a pipe in `tests/random/sweep.sh` hid the exit status, so a size with differences would still end with `R1 SWEEP: PASS`. Fixed and re-checked with a stub that always fails.
- **The layout fails hold timing** ([#21](https://github.com/TuriChips/chip-systolic/pull/21)). Leo reported it as it was and ran no repair, so the layout carries no speed claim.

## Not done
- **Spec §10's one open item:** Mead & Conway §8.3 and the SIAM *Sparse Matrix Proceedings* printing were not read, so KL has not been compared against them. No test depends on it.
- **LU decomposition on the hex array and triangular solve on the linear array** (KL §5, §6): they need KL's special reciprocal/division processor, which has no meaning at our integer width.
- **The DFT array with on-the-fly twiddle factors** (KL §7.2, pp.24-26).
- **Coalescing idle processors** (about w/2 cells for the linear array, about w1·w2/3 for the hex array): every cell here is built and clocked.
- **The host and its bus** (KL Fig 1-1): the chip ends at the array boundary; feeding operands in the right order is done by testbenches and the demo's Python.
- **Electrical timing and two-phase clocking:** one global edge-triggered clock instead.
- **Dense problems larger than the array** are split into blocks by host software; no such host software is written.
- **Layout signoff:** no hold repair (hold slack −1.068 ns), no signoff DRC/LVS, no power analysis. A first routed run, not a manufacturable one.
- **AT3's table** re-rolls its problems instead of logging the exact L2/H2 problems that ran (a nit of Beru's, left as is). **AT1** says nothing about the `y` input path (d = 0 in KL Fig 3-3); L2 and R1 cover it.
- **No size comparison with an original chip:** there was no 1978 chip.
- No manufacturing, no real-time electrical behaviour.
