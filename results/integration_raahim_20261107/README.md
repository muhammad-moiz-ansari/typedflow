# Main integration — 7 November 2026

Merged main `f2c1f9d` into `dev-raahim`, merge commit `0c6877e`, without conflicts.
WorfBench scoring additions were saved first in `8c50c03`.

Integrated regression: **667 passed, one skipped**, 78.87 seconds. The skipped
module is `test_gap_plots.py`: the optional analysis/Matplotlib extra is absent
from this environment. This is not a skipped runtime or WorfBench check.

All six recorded WorfBench generation source hashes still match after the merge.
Both reduced-model grids have 400 rows and passed exact offline replay. Primary
has four length-ending failures and its formal scores remain blocked; secondary
has no provider failures and official CPU scoring is still running at this
integration checkpoint. Do not infer completed scores from generation completion.

The full and reduced live evidence directories remain separate and preserved.
Further deadline priorities: complete result packaging, R-L baseline implementation
and evaluation, final reproducibility/demo/report. R-S is an allowable scope cut.
