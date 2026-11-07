# Approved reduced held-out evaluation

The group head explicitly approved "Run the reduced held-out plan" after reviewing
the 1,350-observation proposal. The versioned selection and complete policies are
in `submission/heldout_reduction_proposal.json`; its approval timestamp is recorded
before any held-out model call.

The scope is 15 tasks (the lexicographically first test ID per domain/template),
three independent repetition seeds 4015/4016/4017, canonical primary qwen35,
unchanged prompts/validators/runtime, and the original deterministic fault schedule.
There is no filtering on expected answers or feasibility. This is a reduced
held-out sample, not the full 60-task test split. Extra fault rates, secondary
executable replication and extra Track A repetitions are explicitly omitted.

| Stage | Observations |
| --- | ---: |
| g1, seven conditions | 315 |
| g2, five systems at 0/.25 | 450 |
| ablation, two removals at .25 | 90 |
| g3, five caps at .25 | 225 |
| M0/M1/R-L, two rates | 270 |
| Total | 1,350 |

All five budget caps run as separate observations; no E3/cap-ten equivalence is
assumed. Unsupported drift remains invalid without resampling; zero model-call
cap retains configured fixed recovery. No prompts, models, thresholds or selection
rules may be changed after test outcomes. Failure to generate a valid plan or
repair remains an outcome, not an invitation to tune on this sample.

`tools/run_reduced_heldout.py` verifies source task SHA-256 values, the selection
rule, builder consistency, exact grid counts, canonical profile and a clean
experiment tree. Actual runs require `v1-freeze` at HEAD. The launcher delegates
to existing `run_grid` and `base_run.grid`; no evaluation acceptance rule changes.
It preserves normal first-attempt sharing and repetition seeds, with a fresh TF
cache and separate R-L cache under `results/heldout_reduced_20261107`.

The PowerShell driver executes sequential stages through the existing guard:
70 C launch/pre-request threshold, 86 C stop and 2 GiB available RAM floor. Guard
interruptions retain rows/cache and resume the same frozen stage. A non-guard
failure stops for inspection rather than altering scope. Status is written to
`job-status.json`, per-stage logs and `orchestrator.pid`.

Pre-launch checks: 12 focused selection/base/guard tests passed. Source selection
and grid preflight passed with 15 tasks and exactly 1,350 planned observations.
No runtime, prompt, schema, model profile or task content changed in this batch.

After generation: audit all rows, reconstruct responses/errors offline without
fresh inference, compute per-repetition/per-domain descriptive tables and update
the paper. Invalid rows must remain visible and may block confirmatory reporting.
The pre-run estimate of 2–5 hours plus cooling is provisional; use actual timings
as they become available. Neither `v1-freeze` nor this approval is the final
`phase2-final` submission release.
