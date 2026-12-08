# synth/ (Leo)
`synth/run.sh` maps each block to `sky130_fd_sc_hd` (typical corner `tt_025C_1v80`, `lpflow_*`/probe/delay cells filtered by `sky130/filter_lib.py`) with Yosys, then OpenSTA (inside OpenROAD, `sta.tcl`) times the mapped netlist. No placement, ideal wires and clock: gate delays only. If the liberty file or `openroad` is missing (PR CI) it prints SKIP, exits 0 and leaves the committed report alone. Needs `source <toolchain>/scripts/eda-env.sh`.

Output: `synth/report.txt` (cells, flops, latches, area, worst path per row), logs in `synth/logs/<row>.{yosys.log,stat.txt,sta.log}`.

- Rows: `ips_cell`, `sa_linear#4`, `sa_hex#4,4`, the die `systolic` (from `rtl/files.f`), and `sa_hex#8,8` (informational: the size of roadmap M1; module parameters are set with `chparam`). `ROWS` overrides the list (`label|top|files|NAME=value,...`).
- Each row is synthesized on its own, so the die is not exactly the sum of its two arrays (ABC optimizes each netlist separately).
- `PERIOD_NS` (default 10) is a stand-in clock: the spec has no electrical timing (spec §11). The worst path is reported as data arrival time and slack against it.
- `check -assert` runs on every row: latch-free and driver-clean is asserted.
- Layout: `synth/layout.sh` (needs openroad, klayout, yosys, sky130 PDK; SKIP otherwise) runs OpenROAD floorplan/place/CTS/route (`layout/flow.tcl`) on the die and renders `layout/layout.png` (`layout/render.py`). Env: `UTIL` (25), `PLACE_DENSITY` (0.45), `ROUTE_ITERS` (64), `PERIOD_NS`. Run it with `heavy`. Results are at the end of `report.txt`.
