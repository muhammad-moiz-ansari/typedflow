# Combined manual / free-form baseline comparison

`python -m typedflow.eval.base_run` evaluates the implemented baseline set:

| System | Initial workflow / decisions | Recovery |
| --- | --- | --- |
| M0 | Existing hand-authored domain/template TFSM | None; tool failures remain failures |
| M1 | The identical hand-authored TFSM | Existing fixed retry/declared fallback, zero model calls |
| R-L | Actual pinned LangGraph ReAct and JSON policy bridge | Model-selected next actions; no fixed TF recovery |

All use the same task objects, post-run oracle, tool catalog, fault schedule
seed/rep/tool invocation identities, 20-tool cap and conservative write safety.
Manual workflows execute in the actual pinned Sherpa runtime. Their installed
package source hash and pin are part of the comparison identity. Source hashes
include manual graphs, compiler, runtime, repair and underlying R-L sources.

The `base/1` record preserves the native runtime or native R-L record, shared
outcomes and side effects, realised/rejected faults, recoverability, logical
usage and source run IDs. M0/M1 have zero model tokens; human workflow-authoring
time is not measured. R-L policy calls are not relabelled as TF repair calls.
Unknown token means are null and remain distinct from observed partial totals.
These records are separate from the canonical TFSM generation schema; do not
pass them to a TF-only report pretending R-L produced validated TFSMs.

## Offline dev comparison and replay

```powershell
python -m typedflow.eval.base_run --cache results/rl_dev_20261107/full-dev.sqlite --rl-source results/rl_dev_20261107/full-dev --out-dir results/MY_BASE/comparison
python -m typedflow.eval.base_run --cache results/rl_dev_20261107/full-dev.sqlite --rl-source results/rl_dev_20261107/full-dev --out-dir results/MY_BASE/replay --compare-source results/MY_BASE/comparison
```

This evaluates all 15 dev tasks at 0/.25, one rep: 90 observations. R-L responses
are replayed from the existing exact source/cache, not generated again. Manual
controls are freshly executed. All attempts, including provider-invalid rows,
remain present. Summary JSON/CSV always labels counts descriptive and blocks
formal reporting if any observation is invalid.

Use `--systems M0 M1` for manual-only checks, `--limit-tasks 1` for a small pilot,
and `--allow-live` only when fresh R-L inference is intended. Live R-L execution
still needs the existing temperature/RAM guard; the offline comparison does not
use the GPU. Incompatible resume fails before appending. Exact comparison checks
outcomes, stores, faults and logical usage; manual versions/recovery decisions
must also match. Measured wall-clock differences are not forced equal.

Held-out runs retain the project `v1-freeze` / explicit-unfrozen gate. No test
split is run here. R-S is omitted under the documented deadline cut. Final
cross-system conclusions need coherent frozen TF and baseline evidence and the
approved repetition/scope policy; these dev counts do not establish hypotheses.
