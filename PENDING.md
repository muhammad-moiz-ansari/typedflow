# TypedFlow — remaining work and acceptance checklist

## Final paper preparation complete — 8 November 2026

The final 10-page PDF and matching source ZIP are rebuilt and numerically checked. Mean/sample SD, two full-TF success examples and conditional X1 patch evidence are included. See docs/HANDOFF_RAAHIM_20261108.md (or the same filename within docs) for the current next steps. Actual Turnitin similarity/AI reports, supervisor-access confirmation and group-head submission remain. Historical pending notes below are superseded where contradicted by the final handoff.


## Stop state — 7 November 2026

The shortened 420-row Qwen-only held-out batch, audit and exact replay are complete. No experiments remain running and no paid DeepSeek inference occurred. The updated eight-page paper includes the negative findings. Read [the final stop handoff](docs/STOP_HANDOFF_20261107.md) before acting on historical pending items below. Next work is final review, supervisor-feedback confirmation, real Turnitin reports, phase2-final release and submission; original repetition/coverage and effective live-repair limitations remain disclosed.


## Submission audit and completed evaluation additions — 7 November 2026

See [the current submission audit](docs/PHASE2_SUBMISSION_STATUS.md) for the course E1–E6 map and remaining obligations. Reduced 200-task Track A, final R-L dev and combined 90-row manual/R-L comparison are complete on dev-raahim; source results are linked from the updated README. A paper review draft and deterministic evidence exports are under submission/. These additions do not close frozen held-out evaluation, three-repeat statistics, live patch acceptance, Turnitin or final release gates. Historical sections below retain their original scope/date.


## Mermaid and upload closure — 2026-11-07

Rendered Mermaid is now implemented using Streamlit's locally bundled renderer
(inspector extra now requires Streamlit >=1.67). Desktop/narrow browser review
passed; Graphviz alternative and Mermaid source remain available. U3 is closed.
The real-browser malformed upload was completed: `bad.json` produces the expected
visible parsing error without crashing. Together with the earlier JSON/JSONL
upload and selection evidence, the browser upload follow-up is now closed.
U2 remains only for a second browser/physical-device review: inventory exposes
only the in-app browser, no physical device. R1 remains for hosted success:
GitHub's Actions page visibly returned signed-out 404; no authenticated session
is connected. These are access/verification limits, not model-dependent work.
See `docs/MERMAID_REVIEW_20261107.md`; historical pending text below is superseded.

## Hosted CI follow-up — 2026-11-07

User-supplied Actions run #29: inspector passed; core failed the scripted pilot
provenance check (648 passed, 2 optional skips). The legacy assembler assumed a
sibling Sherpa checkout, absent on the hosted runner. It now reuses the canonical
runner's installed-package hash and configured pin, retaining strict comparison.
Focused offline pilot/runner/import regression: **11 passed, 2 upstream docstring
warnings**. R1 remains open for a hosted rerun with this fix; earlier clean-install
results apply to their recorded source revision.

## Current consolidated open items after remaining-work Phases 1–4

**Checked 7 November 2026.** Phases 1–4 completed their implementation/offline
preparation scope. The following work is **still pending**. The repeated live/
freeze items in earlier phase reports are the same outstanding gates, not four
different tasks. This summary does not assign work to any developer or authorize
inference, experiments, publication or Git operations.

| Still pending | Existing IDs | Evidence needed to close it |
| --- | --- | --- |
| Adequate real-model generation and recovery configuration | D1, L4–L6; model/context/output decisions | Reviewed dev-only model-quality and prompt-fit results on the available host; preserve negative results. Prior smoke checks do not establish adequacy. Do not promote diagnostic contexts/output caps without a decision. |
| Successful live patch and replan | L6 | Real model produces a valid, safe patch/replan and real Sherpa completes correctly, with original requests, responses, usage, versions and oracle evidence. Scripted successes and replayed failures do not close this gate. |
| Supervised live approval and rejection | L8 | A valid live proposal actually reaches approval; approval installs it, while rejection/EOF/error retains the active version, stops later tools and withholds an answer. The saved invalid-patch cases never reached this gate. |
| Exact replay of the newly successful live recovery paths | L6–L8, R2 | Matching recorded repair/replan requests replay offline with original logical usage and no fresh inference. Existing failed-case replay works; it is not successful live repair evidence. |
| Final model-host duration/resource estimate | D2 | Representative successful recovery timing, model loads/cooling and RAM/thermal behavior for the approved grids. Existing timing figures are qualified dev extrapolations, not a final full-grid estimate. |
| Team policy decisions and freeze | F1–F6, S2; secondary context | Recorded decisions for unsupported drift, schedule semantics, cap-zero, G3/E3 reuse, rates, write policy and secondary profile; then reviewed frozen identities and explicit execution authorization. Current proposals/tests are not approvals. |
| Other-browser / physical-device inspection | U2 | Review another supported browser and a physical/narrow device where required. In-app desktop 1280×900 and narrow 390×844 checks passed; they do not establish cross-browser/device coverage. |
| Mermaid diagrams | U3 closed | Native local Mermaid rendering implemented and browser-verified at 1280×900 and 390×844. Graphviz remains expandable; source remains copyable. See `docs/MERMAID_REVIEW_20261107.md`. |
| Hosted CI | R1 | Fresh isolated Python 3.13.12 installation of all extras and dependency compatibility passed (130 packages, exact Sherpa pin and tzdata); full regression: 656 passed, no skips, 2 upstream docstring warnings. Local clean dependencies are verified; hosted CI still requires authenticated job evidence. The unauthenticated read-only API request returned 404, which is not a CI result. See `docs/PENDING_UI_SETUP_20261107.md`. |
| Authorized full frozen grids | E1–E5 | Complete approved g2/g3/abl and cross-model evidence with all tasks/reps, preserved failures, audits and caches. Default G3 CLI runs 900 rows; the 720-additional plan still needs approved cap selection/reuse. No full grids were run in these phases. |
| Actual Gap 2/3 analyses and conclusions | A1–A3 | Valid complete frozen data, declared paired statistics/CIs, final plots/tables and reviewed gap-resolution conclusions. The code and synthetic/descriptive-dev checks are ready; synthetic thresholds are not research findings. |
| Complete frozen offline reproduction | R2 | Rebuild final reports from a clean clone and final cache/records with zero inference. Resolve any required frozen provider-error ledger replay; dev-only replay tools do not establish that general path. Missing cache entries must fail explicitly. |
| Final cache inventory and manual publication | R3 | Stable final cache/artifact hashes, verified offline copies and manually executed approved repository/release publication. A plan is documented; no final cache was published. |

**Model-dependent work stays on an available model host.** Models are absent on
this machine; do not install/download them or start live checks merely because
this checklist lists them. The exact bounded acceptance and future execution
commands/prerequisites are in the linked Phase 2/4 review documents below.

**Separate later human/team work also remains:** A4 human failure labels; A5 a
distinct, disclosed dev-informed v2 cycle; A6 student-authored paper/viva; A7 demo/
submission packaging and final submission. Completion of code does not close them.

Already verified and **not** missing implementation: offline refusal diagnosis,
scripted valid recovery and supervision safety, strict five-case failure replay,
current-record inspector loading, direct no-download imports, local package
smoke, reporting/statistical guards and synthetic plots. Original records/caches
were preserved. “No models downloaded/called” and “no synthetic findings claimed”
are session facts, not additional pending tasks.

Older “Phase N was not started” sentences below are historical phase-end notes;
later dated completion updates and this consolidated list supersede them.

## Gap-analysis readiness — 2026-11-07 (remaining-work Phase 4)

The existing `typedflow.eval.tables` CLI now supports strict Gap 2/3 reports,
breakdowns, conditional recovery/fault counts, cost/frontier/abstention tables and
five standalone labelled plots. H2 (15 pp + .5 recovery) and H3 (within 5 pp + .2
cost reduction) diagnostics reuse task-cluster bootstrap/McNemar after exact
pairing and three-repetition checks. Invalid/unknown-usage observations, mixed
profiles/sources, replay duplicates and incomplete frozen grids are refused, not
silently dropped. Exact-grid resume fingerprints prevent changing/expanding a
saved run's source/profile/tasks/conditions/repetitions. Current integrated files
are preserved by the legacy assembly helper rather than overwritten from an old ref.

**A1–A3 remain open:** this is implementation/synthetic/descriptive-dev
verification, not completed research analysis. **R2/R3 remain partial/open** for
frozen clean-clone replay, any general frozen provider-error replay integration,
and manual cache publication. The actual runner has no `--caps` option: default
G3 executes 900 rows; 720 additional requires an agreed cap-selection/reuse plan.
See [the reporting/execution handoff](docs/GAP_ANALYSIS_READINESS_20261107.md)
and `results/gap_analysis_preparation_20261107/` for separated synthetic fixtures
and the unchanged 30-row dev source's descriptive report. No live inference,
held-out execution, freeze, publication or policy selection occurred. Models
remain unavailable here; L6/L8 and F1–F6 remain open. Human/team A4–A7 are unchanged.

## Inspector/setup update — 2026-11-07 (remaining-work Phase 3)

Current `runtime`-wrapped acceptance and diagnosis records now load in the
inspector/CLI without changing evidence. Offline replay and acceptance status
are explicit. Real imports passed with downloads forbidden; redundant production
NLTK suppression was removed. Local package build/install smoke passed on Python
3.13 with existing dependencies. Core regression: **630 passed, 1 optional UI
module skipped**, with **all 6 actual Streamlit checks passed separately**.
See [the setup review](docs/INSPECTOR_SETUP_REVIEW_20261107.md).
U2 is partially verified at 1280×900 and 390×844 in the in-app browser; another
browser/physical-device review is still unavailable. U3 remains an explicit
presentation decision. R1 remains open for hosted CI and clean-environment
dependency installation; the existing workflow was reviewed and pytest pipeline
failure propagation hardened, not dispatched. No live model gates were closed;
models remain absent here. Phase 4 was not started.

## Bounded acceptance preparation — 2026-11-07 (remaining-work Phase 2)

The existing five-case acceptance tool now requires explicit live permission,
rejects missing offline caches and validates source case/task/profile/budget/
schedule/initial-plan identities before replay. Every source replay request must
have a matching recorded frame, including replan; unrelated cache hits cannot
fill an evidence gap. Replay verifies state/belief/store, decisions/versions,
faults, logical usage and zero fresh inference. Five live-derived cases replayed;
retry/fallback/zero-budget safety pass, while both invalid drift proposals still
fail acceptance. See [the review packet](docs/RECOVERY_ACCEPTANCE_REVIEW_20261107.md)
and `results/recovery_acceptance_preparation_20261107/`.

**L6/L8 remain open**: no successful live patch or live replan evidence was added.
Models are absent here; bounded model-host checks require separate authorization.
**F1–F5, secondary context and S2 remain proposed decisions**, not approvals.
The packet records code/test consequences for alternatives and the exact guarded
canonical-profile command; no experimental policy or write trust changed.
Phase 3 UI/setup work has not started. Existing stable pending IDs are unchanged.

## Recovery diagnosis update — 2026-11-07 (remaining-work Phase 1)

The saved compact-context failure was reproduced offline with real Sherpa,
original request hashes/usage and zero provider access. Invalid producer edits
remain rejected; the second call requires an estimated 2,878 tokens versus 2,241
remaining, including the effective 512 output reserve. Runtime cost now exposes
allowed/denied recovery preflights without changing prompts, budgets or policy.
See [the diagnosis and commands](docs/RECOVERY_DIAGNOSIS_20261107.md).
**I3 targeted offline accounting/diagnostics coverage is verified; this does not
close all integration/review work. L6/L8 remain open.** Models are absent on this
machine: all remaining live/model-quality checks must be performed on an available
model host in a separately authorized session. Prior teammate live smoke results
remain evidence; no repeat model installation or live inference was attempted.
Phase 2 and freeze decisions F1–F6 were not undertaken.

## Dev-validation update — 2026-11-07

**Later GPU-only update:** the separate 3,000-token output pilot completed in
`generation-3000-live-verified`: 21/21 rows, 9 correct, zero provider-invalid.
The same selected tasks at 1,500 tokens also gave 9 correct; no improvement is
demonstrated. All 21 replay identically without inference. No research code or
canonical profile changed. See [completed pilot](results/recovery_followup_20261107/COMPLETED_PILOT.md).

**Follow-up:** explicit repair format, bounded schema feedback, lossless small-graph
context deduplication and mixed-source resume rejection are now implemented.
Final offline suite: **618 passed**. Controlled live repair still fails on both
models; even the separate 512-token repair profile remains budget-limited after
an invalid first proposal. The 3,000-token generation diagnostic was stopped by
RAM guards and is incomplete. L6/L8 and freeze readiness stay open. See
[follow-up evidence](docs/RECOVERY_FOLLOWUP_20261107.md) and the concrete
[F1–F5 review packet](docs/FREEZE_DECISIONS_RAAHIM.md).

The bounded dev batch is recorded; see [the handoff](docs/DEV_VALIDATION_20261107.md). Both 105-row model grids and all four requested small pilots finished. A pre-existing DAG plan-pool collision and generation-policy metadata were corrected; strict recorded-error replay preserves logical usage without fresh inference. Final suite: 615 passed, no skips.

This does **not** close freeze readiness. Both models retain provider-invalid observations and weak TFSM success. Controlled retry/fallback and zero-budget stopping passed; the live drift patch was invalid, so valid local repair and supervised acceptance/rejection remain open (L6/L8). The real oversized-input probe rejected overflow, and an 8,192-context secondary trial fit the laptop, but canonical context selection still needs team sign-off. D2 timing figures are qualified dev scenarios, not a final grid-duration commitment. F1–F6 and held-out experiments remain outstanding; no tags or main merges were made.

Updated 2026-11-06 on `dev-basit`/`main` (see the closed items and status notes below; evidence in `results/pilot/README.md`). Last full audit: **2026-11-05**, branch **`dev-moiz`**, HEAD
`2f449f5c09992c2e2b566be2179bb976b374cf6a` before this documentation change.

## 1. Read this first

**Core implementation through handoff Phases 0–7 and its offline/stubbed
acceptance checks are complete. The full project work is NOT yet
complete.** Live validation, ordinary branch integration, frozen experiments,
analysis and shared course deliverables remain.

This is the consolidated current checklist. Earlier “pending” sentences in
`PROGRESS.md` describe the state at the end of each phase; do not treat all of
them as still open. An unchecked item below means outstanding or not yet evidenced
in this checkout, not necessarily that nobody has worked on another branch.

Sources reviewed:

- [CONTEXT.md](CONTEXT.md), especially §§9–14: requirements and schedule.
- [PROGRESS.md](PROGRESS.md), especially Moiz's latest Phase 6/7 entries.
- [HANDOVER.md](docs/HANDOVER.md).
- Local `origin/dev-raahim:docs/EXPERIMENT_AMENDMENTS.md` and
  `origin/dev-raahim:configs/models.yaml`, read without switching branches.
- [Experiment integration](docs/EXPERIMENT_INTEGRATION.md),
  [supervised demo](docs/SUPERVISED_DEMO.md),
  [recovery](docs/RECOVERY.md), and existing implementation/evidence.

**Approved amendments supersede old model/concurrency/pricing text in CONTEXT:**
primary `qwen35` = Qwen3.5 4B, secondary `qwen3` = Qwen3 8B; local Ollama only,
concurrency 1, zero API charges, separate unmeasured hardware/electricity costs.
Do not revive the old paid DeepSeek setup or 8-worker default.

Creating this checklist does **not** authorize model downloads, live inference,
full experiment runs, branch merges, tags, commits, pushes or publication. Obtain
the applicable run/freeze authorization before those actions. Preserve historical
evidence and use fresh output paths.

### How to close an item

Keep its ID stable. Mark it `[x]` only when the stated acceptance evidence exists.
Record the completion date, exact command/config, source/model/data versions, outcome
and evidence path. “Implemented,” “stub verified,” “live verified,” and “full
experiment completed” are different statuses. Do not replace a live check with a
stub result. If a requirement is deliberately changed, link the team decision.

## 2. Already done — do not re-list as missing implementation

| Area | Verified status / evidence |
| --- | --- |
| Model adapter and accounting | Native Ollama adapter, JSON/text settings, protocol compatibility, SQLite, error handling and token/latency metadata verified with stub transport. Live compatibility remains open. |
| Compiler/runtime | Actual pinned Sherpa execution, refs/guards, limits, isolation and DAG execution verified. |
| Faults/monitoring | Deterministic paired schedule, all five effects, persistence, failure classification and rejected-target evidence tested. Policy sign-off remains open. |
| Repair | All six patch operations, validation, versions/diffs, invalidation/resume, retry/fallback/replan, budgets and safe-replay refusal tested with scripted providers. |
| Scheduling | Tools, fixtures, alternates/decoy, DST/time rules, solvers/templates, 25 cases, manual workflows and audited identical-booking retry tested. |
| Three-domain oracle sanity | Exact teammate sources in isolated assembly; 75 manual/control cases passed the oracle. This is not a branch merge. |
| Phase 6 boundary | g2/g3/abl/g2x adapters, plan sharing, IDs/provenance, joined usage and unchanged team reporting tested in isolated assembly. |
| Saved Phase 6 pilots | [Evidence](results/phase6_stubbed_dev_20261105/README.md): 81 stubbed dev rows plus 81 offline replay duplicates. Synthetic usage/manual responses; not live experiments or 162 independent samples. |
| Phase 7 | CLI run/inspect, supervised approval/rejection, offline records, optional Streamlit inspector and actual-runtime drift demo implemented. |
| Saved Phase 7 demo | [Evidence](results/phase7_demo/README.md): approval installs the patch and returns `{"count":4}`; rejection preserves version 0 and abstains. Scripted model and approval inputs. |
| Latest recorded tests | 374 root tests passed; one optional Streamlit module skipped in ordinary environment, then its 2 real AppTest checks passed separately; 4 archived baseline tests passed. These are recorded results, not a new run during this audit. |

## 3. Suggested execution order

1. Resolve shared integration and pre-freeze decisions (I/F items).
2. Make both models available under separate authorization; perform L items.
3. Complete live dev pilots, ceiling checks and hardware estimates (D items).
4. Freeze the reviewed system and authorize the full grids (F/E items).
5. Run analysis, failure labelling, v2, reproduction and submission work (A/R items).

UI follow-ups and the upstream import fix can proceed independently.
**Update 2026-11-08 (Basit): held-out repetitions 1 and 2 (`results/heldout_rep1_20261108`, `results/heldout_rep2_20261108`: 360 model rows + 60 manual controls each) and the held-out LangGraph baseline (`results/heldout_rl_20261108` rep 0, `results/heldout_rl_reps_20261108` reps 0-2, 90 rows) were run on the unchanged `v1-freeze` sources and replayed exactly. The three-repeat design is now complete for the 15-task subset. The 8B model was also run on the 15 held-out tasks for repetition 0 (`results/heldout_8b_20261108`). 8B repetitions 1 and 2 (`results/heldout_8b_rep1_20261108`, `results/heldout_8b_rep2_20261108`) gave outcomes identical to repetition 0 on all 255 rows each. The 8B ablation, budget-cap and manual grids were also run for all three repetitions (`results/heldout_8b_*`, `results/heldout_8b_base_20261108`): full TF 0/15 at every cap, no-validator ablation 1/0/0 of 15, no-history 0, no passing recovery. Not done: the other 45 test tasks. The paper and README still describe one repetition (full TF 0/15); they need the repetition-1 results (full TF 1/15 at each rate, first held-out generated plan that met a fault and recovered, by fixed retry, not a model patch) before submission.**
**Update 2026-11-06: the next steps after Basit's Windows pilots are assigned to Raahim. See
[docs/HANDOFF_RAAHIM.md](docs/HANDOFF_RAAHIM.md) (hints for the remaining `tfsm` logic errors, full dev run, re-run of
the g2/g3/abl/g2x pilots, the 8B context decision, F1-F5 and the freeze). Everything else is still for the team to divide.**

## 4. I — pending integration / implementation handoffs

- [x] **I1 — Reviewed ordinary branch integration.** Integrate the reviewed product domain, shared task builder,
  evaluator and canonical model config into the agreed checkout. They are currently
  exercised through selected local-ref sources in disposable assembly; that does
  not complete integration. Close with integrated revision and successful normal
  three-domain commands outside assembly.
  **Closed 2026-11-06 (`dev-basit`):** the product domain, shared task builder, oracle and model config are merged on `dev-basit`; `tests/test_three_domain_integration.py` runs all 75 tasks with their manual workflows through the real runtime and oracle with no assembly (75 pass).
- [ ] **I2 — Canonical shared experiment harness and agreed schema.** `typedflow/eval/run.py`, `eval/systems.py` and
  frozen experiment configs are not present in this checkout; the available team
  ref used for Phase 6 lacked the canonical runner. Integrate/finish the team-owned
  harness rather than promoting the dev-only pilot into a competing full runner.
  Wire the implemented systems, shared initial plans, repetitions, faults, oracle and report
  outputs. Close with a reviewed schema and non-interactive integration run.
  *Status 2026-11-06 (`dev-basit`), still open:* `typedflow/eval/run.py` now exists on `dev-basit` and ran live non-interactively for g1/g2/g3/abl/g2x (small dev pilots). The reviewed schema and team sign-off are still needed.
- [ ] **I3 — Verify the integrated record contract.**
  Check run/condition IDs and no collisions; initial-plan sharing and independent
  reps; prompt/task/source/model hashes; workflow versions/diffs and timestamps;
  realised/rejected faults and recovery denominators; generation plus recovery
  costs, logical versus fresh-inference usage and missing usage. No silent invalid
  row dropping. Rebuild reports from the emitted JSONL and preserve raw failures.
  *Status 2026-11-06 (`dev-basit`), still open:* `python -m typedflow.eval.audit runs.jsonl` checks identity, hashes, seeds, usage sums, unknown-vs-zero usage, plan sharing and counts invalid rows; 0 errors on all live pilots. Realised faults, recovery denominators and diffs were not exercised because no recovery ran (see `results/pilot/README.md`).
- [ ] **I4 — Amended Gap 1 diagnostic interface coordination.** The team harness must implement
  G1-U2/G1-V2 with an identical cached first graph, exactly one second attempt per
  arm, no extra format repair, at most 15 validator issues, first contract-valid
  candidate selection without oracle access, and paired token/statistical logs.
  Confirm the provider/cache interface works with it; do not claim these runs exist.
- [x] **I5 — Scheduling integration regression.** After integration, recheck 25 scheduling / 75 total cases,
  5 dev + 20 test per domain, 2 infeasible test cases per domain, 15 manual
  workflows and exact outputs/side effects/abstentions with pinned timezone data.
  Prior isolated checks passed; this closes the ordinary-checkout integration.
  **Closed 2026-11-06 (`dev-basit`):** same test: 25 tasks per domain, 5 dev + 20 test, 2 infeasible test tasks per domain, 15 manual workflows, 75/75 oracle passes in the ordinary checkout.

## 5. L — pending real Ollama tests (both profiles)

Blocked until models are available and live access is authorized.
Run profiles sequentially, unload between them, preserve all failures and use
separate caches/output paths. Never silently truncate prompts or download a model
as an incidental smoke-test step.

- [x] **L1 — Pinned identity/environment.** Verify native local endpoint, Ollama
  version `0.40.4`, Q4_K_M, configured full digest for each tag and actual hardware.
  Recheck against the canonical file; do not silently substitute another model.
  **Closed 2026-11-06 (`dev-basit`):** Ollama 0.40.4, both tags Q4_K_M, both full digests equal `configs/models.yaml`, RTX 3070 Laptop 8 GB. Evidence: `results/live_validation_20261106/smoke.json`.
- [x] **L2 — JSON and text compatibility.** Run both modes on `qwen35` and
  `qwen3`; inspect real responses and parsing. Confirm thinking disabled,
  temperature 0, seed `4015 + rep`, 1,500 output cap and no silent context shifting/
  truncation. Save request/settings and response evidence.
  **Closed 2026-11-06 (`dev-basit`):** JSON and text smoke passed on `qwen35` and `qwen3` (`smoke.json`); settings come from the pinned profile (thinking off, temperature 0, seed 4015+rep, 1,500 output cap) and the adapter sends `truncate:false, shift:false`, so overflow is an explicit error, never silent truncation.
- [ ] **L3 — Actual usage and failure accounting.** Verify reported input/output
  tokens, complete versus incomplete responses, latency including model load,
  purpose totals and cache flags. Missing counts remain unknown, not measured
  zeros. Confirm provider errors do not become cached successful completions.
  *Status 2026-11-06 (`dev-basit`), still open:* live runs report real token counts and latency (including model load) and the audit confirms usage sums and cache flags; the provider-error path was not triggered live.
- [ ] **L4 — Real context limits/overflow.** Measure representative and largest
  dev generation, regeneration, repair and replan prompts across all domains.
  Check primary 8,192 and especially secondary 4,096 context with output allowance.
  Verify actual overflow is explicit. If required prompts cannot fit, revise the
  profile/context strategy on dev, verify memory, retest and document before freeze.
  *Status 2026-11-06 (`dev-basit`), still open:* no overflow on the 8B 4,096 context in the pilots (largest prompt 3,230 tokens), but headroom is thin, and the estimate that reserves the full 1,500-token output cap flags 11/15 dev `tfsm` and 6/15 `tfdag` prompts (`python -m typedflow.experiments.prompt_budget`). Repair and replan prompts and larger tasks were not measured. No profile change was made: it needs the team's decision.
- [ ] **L5 — Live generation → validation → Sherpa execution.** Exercise dev
  tasks across CRM/product/scheduling, including branches, infeasibility and
  writes. Use the shared oracle and side-effect comparison, not terminal success
  alone. Preserve actual invalid plans/abstentions; do not tune on held-out tasks.
  *Status 2026-11-06 (`dev-basit`), still open:* live generation, validation, execution and the oracle ran for 3 dev tasks (one per domain) on both models. Branches, infeasible tasks and writes were not covered. 0 of 3 first-attempt `tfsm` plans were valid on either model; see `results/pilot/README.md`.
- [ ] **L6 — Live repair/replan acceptance.** Verify persistent drift reference
  repair, retry/fallback, replan, guided rejection and budget/context boundaries
  with real responses. Record schemas, versions, invalidations/resume and actual
  usage. Existing scripted acceptance is not evidence of model repair quality.
- [ ] **L7 — Live-derived SQLite replay.** Replay identical generation and repair/
  replan requests without provider access. Check outcomes/versions and original
  logical usage, with zero new-inference tokens. Verify offline misses fail
  explicitly and repetitions/model settings/cache scopes remain separate.
  *Status 2026-11-06 (`dev-basit`), still open:* generation replay is verified (21/21 identical outcomes and versions, 0 fresh tokens, explicit failure on a cache miss). Repair and replan replay is untested because no repair ran live.
- [ ] **L8 — Supervised live acceptance and rejection.** Verify both decisions
  after a real validated recovery proposal, including fallback/replan changes.
  Rejection must retain the installed version, withhold the answer and stop later
  tools. Confirm EOF/callback failure safety and replay with matching approvals.

Exact first smoke commands, **only when authorized and models are available**:

```powershell
New-Item -ItemType Directory -Force tmp | Out-Null
git show origin/dev-raahim:configs/models.yaml | Set-Content -LiteralPath tmp/pending-models.yaml -Encoding utf8
tmp/python313/python.exe -m typedflow.llm.smoke --config tmp/pending-models.yaml --profile qwen35 --mode json
tmp/python313/python.exe -m typedflow.llm.smoke --config tmp/pending-models.yaml --profile qwen35 --mode text
tmp/python313/python.exe -m typedflow.llm.smoke --config tmp/pending-models.yaml --profile qwen3 --mode json
tmp/python313/python.exe -m typedflow.llm.smoke --config tmp/pending-models.yaml --profile qwen3 --mode text
```

The scratch Python path is machine-specific. On a clean machine use an installed
supported environment. Full live dev-pilot and supervised commands are in
[EXPERIMENT_INTEGRATION.md](docs/EXPERIMENT_INTEGRATION.md) and
[SUPERVISED_DEMO.md](docs/SUPERVISED_DEMO.md). Choose fresh assembly/output names.

## 6. F/D — decisions, dev pilots and freeze gates

- [ ] **F1 — Unsupported drift policy.** Confirm how
  scheduled schema drift on a tool with no declared revision is treated. Current
  safeguard fails explicitly, logs rejection and marks evidence invalid; it does
  not resample or invent a schema. Record the agreed treatment/denominator.
- [ ] **F2 — Shared schedule semantics.** Sign off on exact SHA-256
  encoding, seed/rep/tool/invocation identity, class order, persistent-fault
  precedence and recoverability definitions across systems. Byte-level tests
  already exist; team agreement and integrated pairing still need closure.
- [ ] **F3 — Cap-zero meaning.** Current behavior is
  zero recovery LLM calls while deterministic retry/fallback remains allowed.
  Approve this interpretation or revise/retest before freeze.
- [ ] **F4 — G3 cap-10 reuse mismatch.** G2 E3 is
  **10 LLM calls / 60 tools / 40,000 recovery tokens**. G3 TF cap 10 is
  **10 / 20 / 4,000**. These are different conditions and cannot be pooled.
  G3 cap 2 can reuse equivalent G2 TF. Unless the team approves a plan change, run
  cap 10 separately: 4 additional caps × 60 tasks × 3 reps = **720** extra rows,
  rather than the old 540. All five G3 caps from scratch would be 900 rows.
- [ ] **F5 — Final fault-rate/run configuration.**
  CONTEXT g2 has 0/.10/.25/.50. Current pilots use 0/.25 only; this is not approval
  to cut .10/.50. Explicitly approve the cut order if needed, update final configs
  and expected counts. Recalculate amended g1 counts as well.
- [ ] **D1 — Live dev pilots and ceiling checks.** Validate the
  models/runtime/repair/scheduling paths. Run small dev-only pilots per requested
  experiment, inspect oracle validity, prompt fit, budgets, fault pairing and
  usage. Apply the CONTEXT dev ceiling check (>80% executable G1-A triggers task
  hardening). Retest after any dev-informed change.
  *Status 2026-11-06 (`dev-basit`), still open:* small dev pilots ran for g1, g2, g3, abl and g2x. The ceiling check was not triggered (0% executable, not >80%): the opposite floor effect. Every TF/E-series plan failed static validation in g2/g3/g2x, so faults and recovery were never exercised. A full 5-task-per-domain dev run was stopped by memory pressure after 27 of 105 rows and was not restarted. **Later 2026-11-06:** prompts, retry hints and one example were changed on dev only (commits 438998c, 4cc7c03, 7c2d718; wording only, validator rules unchanged). Small g1 pilot, 4B, 3 tasks: `tfdag` oracle pass 2/3 -> 3/3, `tfsm` 0/3 -> 1/3, no V001 errors left; remaining failures are plan-logic errors (V022/V031/V033/V045/V046/V047/V050/V060). The g2/g3/abl/g2x pilots predate this change and must be re-run. **Assigned to Raahim**, see `docs/HANDOFF_RAAHIM.md`.
- [ ] **D2 — Hardware-based duration estimate.**
  Measure uncached live generation/recovery/model-load timings and estimate each
  final grid for sequential local inference, including failures/retries. Stub or
  cache timing cannot establish a live estimate; current manifests leave it null.
  *Status 2026-11-06 (`dev-basit`), still open:* mean fresh call 13.4 s (4B), 15.1 s (8B), including reload (`keep_alive: 0`). A grid estimate needs runs where recovery actually happens.
- [ ] **F6 — Reviewed v1 freeze and explicit run authorization.** Freeze integrated code and Sherpa pin, data/splits, prompts, schemas,
  budgets/policies, model profiles/digests, seed/reps, final configs and counts.
  Record the approved revision/tag/manifest through the team's authorized process.
  Only then authorize full runs. This checklist does not create a freeze/tag.

## 7. E — pending full experiments

**None of the following is closed by the saved stub pilots.** Shared runner and
freeze gates above must be satisfied. Use 60 held-out test tasks, 3 repetitions,
fresh evidence directories, and no test-driven tuning.

| ID | Required run | Expected count / caveat |
| --- | --- | --- |
| **E1** | g2: B0/E0/E1/E3/TF, primary | Four planned rates: 3,600 rows; two approved minimum rates would be 1,800. Record which plan is approved. |
| **E2** | g3: TF caps 0/1/2/4/10 at .25, primary | Resolve F4. 720 additional rows if only equivalent G2 TF cap 2 is reused; 900 if all caps run fresh. |
| **E3** | abl: TF-no-validator and TF-no-history at .25, primary | 360 rows. Runtime schema enforcement and repair safety remain enabled. |
| **E4** | g2x: B0/E0/E1/E3/TF at 0/.25, secondary | 1,800 rows; verify primary/secondary condition and fault settings are comparable. |

- [ ] **E5 — Save and audit all raw evidence.** For each completed experiment,
  retain `runs.jsonl`, cache, source/model/data/prompt hashes, versions/traces,
  realised/rejected faults, usage and run/failure counts. Check condition/task/rep
  coverage and identity collisions. Report invalid runs explicitly; do not hide
  them or treat replay duplicates as independent samples. Produce schema-compatible
  summaries/tables with the team evaluator.
- [ ] **E6 — Keep v2 separate.** Never overwrite frozen v1 or pool conditions
  with changed settings/source/prompts. Save later revisions under new identities
  and output paths with an explanation of what informed the change.

No exact full-grid launch command is claimed yet: the agreed canonical runner/
configs must exist first. The Phase 6 frontend accepts dev-only sampling and is
not a full experiment runner.

## 8. U/S — UI checks and intentional limitations

- [x] **U1 — Browser upload interaction.** Upload real JSON and
  multi-run JSONL through the inspector; verify run selection, correct display,
  malformed/empty file errors and that loading never executes a workflow/model.
  Path loading and actual headless selection already passed; uploads remain open.
  **Closed 2026-11-06 (`dev-basit`):** `tests/test_inspector_streamlit.py` uploads real JSON and multi-run JSONL, a BOM file and seven kinds of bad file through the Streamlit upload widget (headless AppTest) with model and network calls patched to fail. Not a real-browser check; U2 stays open.
- [ ] **U2 — Responsive/cross-browser review.** Check narrow/mobile
  and other supported desktop browsers: diagrams, version columns, long JSON/diffs,
  scrolling, selection and error messages. Current desktop browser layout passed.
  **Partial 2026-11-07:** in-app browser at 1280×900 and 390×844 verified desktop
  side-by-side / narrow stacked versions, scrolling, saved approval/rejection and
  current model-failure replay labels, plus missing-file errors. Screenshots:
  `results/inspector_review_20261107/`. Another browser/physical device and real
  browser file-upload interaction were not claimed in that earlier review.
  **Follow-up 2026-11-07:** real-browser single JSON upload and multi-run JSONL
  upload/selection now verified, including rejected-run null output/version 0.
  Malformed-upload browser follow-up remains after automation connection loss;
  another browser/physical-device coverage is still pending. See
  `docs/PENDING_UI_SETUP_20261107.md`; headless invalid-upload tests remain separate.
- [x] **U3 — Confirm diagram presentation acceptance.** CONTEXT describes Mermaid diagrams. Current inspector renders local
  Graphviz previews plus Mermaid source; CLI prints Mermaid source. Explicitly
  accept this presentation or implement/test a local Mermaid renderer if literal
  Mermaid rendering is required. This is a documented difference, not a claim
  that current previews are broken.
- [x] **S1 — Upstream Sherpa import-time NLTK behavior.** Remove/defer the unused citation-resource
  download or provision the optional resource explicitly. Verify imports with
  network disabled and no downloader monkeypatch; update the reviewed pin if
  required. Current CLI/test suppression is a workaround, not the upstream fix.
  **Closed 2026-11-06 (`dev-basit`):** Sherpa fork commit `679f4fa` downloads NLTK punkt lazily; the pin is bumped and `import sherpa_ai` works with `nltk.download` disabled and no patching. The TypedFlow-side patches are harmless leftovers and can be removed later.
- [ ] **S2 — Confirm conservative write-replay policy is sufficient.** Audited identical CRM writes and scheduling bookings
  can retry safely. Unknown writes, changed completed writes, unsafe rewinds and
  post-write replans are intentionally refused. Product/other write policies need
  explicit audit if experiments require them. Add tests before granting more
  replay trust; do not broadly allow writes merely to improve success rates.
  *Status 2026-11-06 (`dev-basit`), still open:* audit pins added (`tests/test_write_safety_audit.py`): the trusted set is exactly the audited write tools `create_ticket`, `escalate_ticket`, `book_meeting`, the product domain has no write tools of its own, and unaudited tools are refused. Whether the policy is sufficient for the experiments is still the team's call.

## 9. A — remaining analysis and course work

- [ ] **A1 — Gap 2 analysis/plots.** After real frozen runs, report TF
  versus E0/B0/fixed recovery, task success and conditional recovery, per-class
  recoveries and realised counts, domain/difficulty/branch breakdowns, and success
  versus fault rate. Use H2's declared criteria, including recovery rate ≥ .5.
  **Implementation ready 2026-11-07:** strict tables/plots and the ≥15 pp H2
  threshold are tested with synthetic data. Valid frozen results are still absent;
  the current one-rep/no-fault G2 dev report does not infer H2/H3 or recovery cost.
- [ ] **A2 — Gap 3 analysis/plots.** Compare TF/E3 and budget caps,
  success/cost frontiers, recovery tokens/tool calls and abstention. Apply H3's
  ≤5 percentage-point success difference and ≥20% mean recovery-token or tool-call
  reduction criteria. Do not compare mismatched budgets as one reused condition.
  **Implementation ready 2026-11-07:** cap/settings identities, explicit cap-2
  sweep projection and non-reuse of E3 as TF cap 10 are covered. Cost/frontier
  plots require observed faults and label missing observations. Full grids and
  actual conclusions remain pending.
- [ ] **A3 — Statistics/report integration.** Use all 3 reps,
  task-paired bootstrap with 10,000 resamples/seed 4015, effect sizes and 95% CIs,
  exact McNemar on per-task majority success, and the declared recovery denominator.
  Fill the Gap 2/3 rows in the team gap-resolution table and supply ablation,
  per-fault-class and cross-model inputs. A one-rep pilot cannot establish these
  significance results. Keep Track A/B separate and report local API charge zero
  separately from hardware/electricity costs.
  **Implementation ready 2026-11-07:** strict report entry point, paired
  bootstrap/McNemar, exact H2/H3 threshold checks and explicit frozen-manifest
  coverage guards are tested. Synthetic checks do not close actual analyses;
  confidence-interval interpretation and final gap-resolution conclusions still
  require the approved frozen data and review.
- [ ] **A4 — Human failure labels.** Sample 10 failed runs each for TF/E0/B0/R-L, seeded and
  domain-stratified; export objective, versions/diagrams, trace and decisions.
  Humans apply the agreed taxonomy and retain `results/failure_labels.csv`.
  Report insufficient available failures honestly rather than fabricating cases.
- [ ] **A5 — Dev-informed v2 cycle.** After frozen g1/g2, analyse dev failures only, make targeted
  reviewed fixes, record/tag v2 through the authorized process, run the specified
  TF-v2 g2-at-.25 test evaluation, and report v1/v2 separately with disclosure.
  Agree the final repetition/count configuration; do not interpret “once on test”
  as permission for repeated test-set tuning.
- [ ] **A6 — Student-authored paper contribution and viva.**
  Write the paper material yourselves using verified tables/figures and
  notes; explain model settings, runtime/repair, scheduling, budgets, limitations
  and results. Do not treat generated paper prose as this deliverable. Prepare
  to explain the full system and its reproducibility.
- [ ] **A7 — Submission/demo packaging.** Rehearse
  the documented offline demo from a clean supported setup and keep the recorded
  recovery backup accessible. Coordinate any required presentation/video format,
  student-run similarity/AI-writing reports, repository cleanup and final course
  submission. Saved JSON demo evidence already exists; it is not a claim that
  every submission-format requirement has been completed.

## 10. R — reproducibility, CI and documentation closure

- [ ] **R1 — Clean-environment install and CI.** The existing `.github/workflows/tests.yml` still needs hosted execution evidence.
  Provide the required no-API-key GitHub Actions checks with a Python version
  compatible with the pinned Sherpa fork (the session used 3.13; existing 3.14 is
  unsuitable). Install actual dependencies/pinned timezone data; do not rely on
  ignored `tmp/`. Ensure required runtime tests execute rather than silently
  skipping because Sherpa is absent. Exercise the optional UI checks separately.
  *Status 2026-11-06 (`dev-basit`), still open:* `.github/workflows/tests.yml` (Python 3.12, pinned Sherpa extra, no API keys, fails if Sherpa tests are skipped, separate inspector job) is written but has not yet run on GitHub.
  **Partial 2026-11-07:** supported Python 3.13 direct imports/core tests and
  optional UI tests pass locally; a scratch-built installed package executes the
  manual order-count workflow and loads current failure records. Existing runtime
  dependencies were reused, so this is not a clean-machine dependency-resolution
  claim. Added pipefail to the workflow's pytest/tee command; no push or CI dispatch.
  **Fresh-environment follow-up 2026-11-07:** installed all declared extras into
  isolated Python 3.13.12 without inherited project dependencies; all 130 installed
  packages pass dependency compatibility checks, including exact pinned Git Sherpa
  and tzdata. Detailed regression outcome/commands and dependency inventory are in
  `docs/PENDING_UI_SETUP_20261107.md`: **656 passed, no skips, 2 upstream docstring
  warnings**; 7 focused UI/import checks also passed. Clean local dependencies are
  verified. Hosted results remain unverified: the read-only
  unauthenticated Actions API returned 404. No workflow was dispatched.
- [ ] **R2 — Integrated full reproduction commands.** The canonical runner,
  audit and table commands exist and have offline integration coverage. CONTEXT's
  illustrative Makefile/core-config wrappers are absent. Finish the approved
  full reproduction handoff for the amended local-only plan,
  then rebuild final tables offline from a clean clone with no model access.
  Verify cache misses fail explicitly and all required artifacts are discoverable.
  **Partial 2026-11-07:** exact grid/replay/audit/Gap 2/3 commands, identity checks
  and current evidence inventory are in `docs/GAP_ANALYSIS_READINESS_20261107.md`.
  Legacy manifests require fresh output paths. Frozen clean-clone evidence,
  reviewed 720-row cap selection and general frozen provider-error ledger replay
  are not claimed by the dev-only replay tools; retain those gaps explicitly.
- [ ] **R3 — Preserve/share the real experiment cache.** After authorized runs, retain the versioned cache used for final
  results; follow CONTEXT's <100 MB repository / otherwise release-asset policy
  through an explicitly authorized publication process. Keep stub and live caches
  separate, record hashes and ensure the offline reproduction can locate them.
  **Preparation 2026-11-07:** the readiness handoff gives a stable-cache size/hash
  inventory and manual publication plan. No final cache was published, committed
  or uploaded; R3 remains open pending the authorized full experiment evidence.
- [ ] **R4 — Reconcile final docs/decisions.**
  Update final docs/configs to the approved local model/concurrency setup, agreed
  G3 reuse/counts, fault rates, policies, integrated commands and final environment.
  Keep historical PROGRESS entries as history; update the current summary and
  this checklist with evidence. Confirm CONTEXT §14 assumptions with the supervisor
  through the team, and record any objections/approved changes.

## 11. Optional work — not required to claim core implementation complete

CONTEXT lists E2/full-replan comparison, secondary-model baselines, and
`typedflow extend` as **stretch**. They are not implemented/validated as complete
experiments by the current evidence. Do them only if the team elects them after
the required work; then specify acceptance tests and extra run counts.
Do not silently add them to the mandatory backlog or substitute them for core
experiments. Track A/g1/baseline implementation and upstream PRs are separate
workstreams; their shared integration dependencies are included above.

## 12. Completion rule

The current evidence supports **core implementation + offline/stubbed acceptance**.
It does not yet support live model compatibility, full frozen experiment completion,
final Gap 2/3 conclusions, integrated clean-clone reproduction or all course
deliverables. Close the applicable IDs above with reviewable evidence before
making those claims. Do not mark the unchecked Runs entry in `PROGRESS.md`
complete because a dev pilot or selected demo succeeds.

**Update 2026-11-08 (Basit, late):** the other 45 test tasks were run for both models at repetition 0 on every model grid (`results/heldout_rest45_4b_20261108`, `results/heldout_rest45_8b_20261108`; 1,080 rows each plus manual controls; audit 0 errors; exact replay). All statistics are collected in `results/final_stats_20261108` (`tools/build_final_stats.py`). The 60-task table is in the paper source. Remaining work for Raahim is in `docs/HANDOFF_RAAHIM_20261108.md`.

**Update 2026-11-08 (Basit, X1):** an exploratory recovery experiment on plans that already pass fault-free was run for both models (`results/x1_exec_recovery_4b_20261108` 700 rows, `results/x1_exec_recovery_8b_20261108` 945 rows; summaries in `results/x1_summary_20261108`, script `tools/analyze_x1.py`). Result: fixed retry/fallback rescues 10-16 faulted runs per model and rate that no-recovery loses; model replan/patch adds 0-4 cells (4B only), none for 8B. Paper has a new subsection and table `tab:x1`.

**ASSIGNED TO RAAHIM (2026-11-08):** all remaining work (verify paper numbers, build the PDF at 8-10 pages, Turnitin and AI reports on the final PDF, `phase2-final` tag, submission by 11:55 PM Sunday 8 Nov) is listed in order in `docs/HANDOFF_RAAHIM_20261108.md`. Experiments are finished.
