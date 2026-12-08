# ref/: reference model (Beru)

`sa_ref.c` / `sa_ref.h`: a cell-level, cycle-level C99 model of `sa_linear` and `sa_hex`, written from spec §2 (pins, cell numbering, entry and exit cells) and §4.1/§5 (the cell, reset) only. It does not use the §6/§7 schedules and has no Verilog in it.
It is used by `tests/random/` (R1). Run one size: `tests/random/run.sh lin 4 1000000` or `tests/random/run.sh hex 4 4 1000000`; all sizes: `heavy tests/random/sweep.sh`; mutation check of the harness: `tests/random/mutants.sh`.
