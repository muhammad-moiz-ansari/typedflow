# Combined M0 / M1 / R-L dev comparison

Fifteen dev tasks × two fault rates × three systems × one repetition gives
**90 observations**. This is engineering/dev evidence, not a frozen held-out
`base` experiment or a confirmatory comparison with TF.

| System | Correct at zero faults | Correct at .25 |
| --- | ---: | ---: |
| M0: manual, no recovery | 15/15 | 4/15 |
| M1: same manual workflows, fixed recovery | 15/15 | 7/15 |
| R-L: LangGraph agent | 2/15 | 1/15 |

Three R-L provider-invalid token-repeat failures remain present. Formal
reporting is explicitly `reporting_blocked`; counts are descriptive over all
attempts. Unknown token means are null, not zero. No rows are omitted or scored
as successes because inference failed. Undefined conditional recovery is null.

Manual controls execute the existing hand-authored graphs in pinned real Sherpa,
with the shared catalog/monitor/fault schedule/oracle, 20-tool cap and write safety.
M0 has no recovery; M1 uses the existing fixed retry/fallback controller and
neither makes model calls. R-L preserves the original exact native records and
source IDs and uses matched task/model/rep/rate settings.

`comparison/` is the final combined grid. `replay/` repeats all 90 observations
with identical outputs, stores, oracle results, faults, usage, manual versions
and recovery decisions; zero fresh inference. Manual controls are executed again;
R-L uses the recorded response/error ledger. Replay rows and the reused R-L
source rows are not new independent model measurements.

`live/` and `initial-base-run.py` preserve the preliminary integration check
before adding token-summary/provenance fields. The result counts are unchanged.
Do not pool preliminary, final and replay rows. The original R-L evidence/cache
remains under `../rl_dev_20261107`.

Summary CSV/JSON are grouped by system, rate and domain. Effective source hashes,
manual graph hashes, profile, seed, installed Sherpa source/pin and policy names
are recorded; incompatible resume is rejected. Native evidence is embedded rather
than pretending R-L generated a TFSM. No GPU job or paid API call was needed.

Use `docs/BASE_COMPARISON.md` for CLI and reproduction. R-S is omitted under the
deadline cut. Held-out evaluation, coherent frozen TF comparison, required
statistics and submission materials remain separate pending work.
