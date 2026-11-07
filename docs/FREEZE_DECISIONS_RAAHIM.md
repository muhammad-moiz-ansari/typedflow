# Freeze review packet — 7 November 2026

Status: proposed decisions for team review, not approvals or a freeze. The assigned
dev-validation batch is complete, including negative model results. The system
is still unsuitable for confirmatory held-out experiments under current settings.

## Decisions to record

| Gate | Proposed treatment | Evidence / consequence |
| --- | --- | --- |
| F1: unsupported drift | Retain explicit rejection and invalid-observation logging; never silently resample. Decide before freeze whether the frozen fault distribution should instead predeclare eligible drift targets. | Current unsupported targets block formal reporting. An eligibility change alters the experiment and needs a versioned amendment and fresh dev checks. |
| F2: schedule | Retain `sha256-json-v1`, seed 4015, compact UTF-8 JSON `[namespace,seed,task_id,rep,tool,k]`, 1-based per-tool invocation. Separate `fault`/`class` hashes; class order timeout, malformed_output, schema_drift, unavailable, persistent_error. | No system/experiment in the hash. First persistent fault wins for that tool. Recoverability is null with no realised fault or a rejected target; otherwise all realised faults must be recoverable. See `typedflow/runtime/faults.py`. |
| F3: cap zero | Zero model repair/replan calls, with existing deterministic retry/fallback permitted. | Current runtime behavior and tests; do not describe this as disabling all recovery. |
| F4: cap 10 | Run G3 TF cap 10 separately from G2 E3. Reuse only equivalent cap-2 observations after checking all effective settings. | E3 is 10 calls / 60 tools / 40,000 tokens; TF cap 10 is 10 / 20 / 4,000. Four additional G3 caps require 720 rows. |
| F5: rates | Preserve G2 rates 0/.10/.25/.50 unless the team explicitly approves a smaller grid. | Existing 0/.25 pilots do not approve a reduction. G2X remains 0/.25 under the current plan. |
| Secondary context | Prefer the measured 8,192-context dev profile for further development; do not promote it silently. | Canonical 4,096 has inadequate estimated headroom for many current prompts. The 8,192 trial fits this GPU, but quality remains poor. |
| Model/output policy | Keep canonical settings unchanged pending a reviewed dev amendment. | Both models failed controlled drift repair. The completed 3,000-token pilot matches the 1,500-token baseline at 9/21 correct, with zero changed oracle outcomes. Smaller repair allowance alone did not enable a second live attempt. |

## Work completed by Raahim versus team gates

The assigned hints, two bounded generation revisions, primary 105-row dev grid,
triggered secondary comparison, g2/g3/abl/g2x pilots, guard/context checks,
audits, replay and timing handoff are delivered. See
`DEV_VALIDATION_20261107.md` and `RECOVERY_FOLLOWUP_20261107.md`.

The follow-up also fixes verbose schema feedback and lossless graph duplication,
clarifies repair fields, and rejects resuming a run directory with different
source/settings. It does not establish model adequacy. L6/L8 remain open.

F1–F5 need recorded team decisions; F6 requires reviewed code/config/data/model
identities and a freeze. No tag, main merge or held-out inference is performed.
Track A, external baselines, analysis, paper and submission work remain project
tasks to assign; they are not silently included in this completed dev batch.

## Grid and duration implications

For 60 held-out tasks and three repetitions, the current executable-track plan
contains 2,520 G1 rows across two models, 3,600 G2 rows, 720 additional G3 rows,
360 ablation rows and 1,800 G2X rows: **9,000 observations**, assuming valid
cap-2 reuse. Running all five G3 caps fresh gives 9,180. This excludes Track A
and external baselines. Do not count replay duplicates as additional samples.

Prior dev timings imply roughly 10.2 hours of model API time for G1 alone across
both models, or 23.3 hours with illustrative per-call cooling. These are scenario
estimates, not a full-project completion promise. Successful recovery timings
and stable RAM availability are still missing; full experiments can take days.
