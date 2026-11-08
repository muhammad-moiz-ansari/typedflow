# PROGRESS — TypedFlow Phase 2

Source of truth for the plan: `CONTEXT.md`. Each member updates THEIR section (and commits it with their own work) in the same commit as the code. Branches: `dev-basit`, `dev-raahim`, `dev-moiz`; `main` only via reviewed merge.

# Basit (`dev-basit`)

## Setup
- [x] Local repo linked to `muhammad-moiz-ansari/typedflow` (origin), branch `dev-basit` (main untouched)
- [x] Sherpa forked: `basitkhvn/sherpa`, cloned to `../sherpa`, pinned `2f75736`, branch `dev-basit`
- [x] Sherpa fix: per-instance `explicit_transitions` + regression test (pushed to fork; Sherpa memory tests pass)
- [x] Invited raahim-ibrar and muhammad-moiz-ansari as collaborators on the fork (pending acceptance)
- [x] `dev-basit` pushed to `muhammad-moiz-ansari/typedflow` (push succeeded)

## Basit's tasks (CONTEXT.md §11/§12)
- [x] D1: `tfsm_schema.json`, `tfdag_schema.json`, pydantic models (`typedflow/spec/`)
- [x] D2: validator V001–V033 + one failing fixture per code + passing base fixture
- [x] D2: CRM tools (+ decoy `get_order_summary`, 4 alternates, drift revisions) + fixtures + shared data tools (`typedflow/catalog/`)
- [x] D2: CRM templates (5 templates, reference solvers) + builder -> `data/tasks/crm/{dev,test}.jsonl` (25 tasks, 2 infeasible)
- [x] D3: validator V040–V070 (definite assignment, path walk, type compat, guards, output) with a failing case per code
- [x] D4: generator prompts (tfsm, tfdag, regenerate, format_repair), toy_weather few-shots, format repair, one guided regeneration (`typedflow/generator/`)
- [x] D4: manual SMs for CRM (5 files); sanity test: all feasible tasks reach `expected` at 0% faults; infeasible ones fail V041
- [x] D5: B0 prompt (`prompts/b0_dag.md`), DAG validator, DAG→TFSM compiler, `typedflow validate` CLI
- [x] D11: Sherpa fork `dev-basit`: `sherpa_ai/memory/sm_spec.py` (JSON SM spec loader + validator, action/condition registries) + tests; memory/policies tests pass (30). Open the upstream PR from `basitkhvn/sherpa` when ready.
- [x] D12: README section on install/usage (config docs still to extend once configs/ exist)

## Open items / decisions to confirm with the team
- `generator/llm_protocol.py` is a minimal LLM Protocol; reconcile with Moiz's `llm/base.py` adapters (wrap or replace).
- `prompts/b0_dag.md` is a WorfBench-*style* prompt; compare with the official WorfBench prompt (Raahim, Track A) before the D6 freeze.
- V020 deviation: a spec with an `abstained` terminal and no `success` terminal is accepted (needed for abstention plans, §8.4).
- DAG abstention plan = empty `nodes` list (valid without a task check).
- `tests/helpers/mini_exec.py` is a test-only interpreter and compare; the real runtime/oracle are Moiz's/Raahim's. 
- `pluck` is declared for string-valued fields (values: array of string) so ids can be type-checked into later calls.
- Ceiling check (D6): run G1-A on dev with the real primary model; harden CRM templates if executable rate > 80%.
- Sherpa is pinned in `pyproject.toml` extra `sherpa` to the fork commit; bump the sha after new Sherpa commits.
- Remaining Basit work depends on others: ceiling check (needs the real LLM adapters), g1 runs (D7), representation analysis (D9), failure labelling (D10), paper (D13-14).

## Integration (2026-11-05)
- [x] Merged PR #1 (Raahim: product domain + eval stack) and PR #2 (Moiz: Ollama adapters, Sherpa runtime, faults, repair, scheduling, inspector) into `main`; `dev-basit` synced. Stale `test_task_builder` case fixed (scheduling now exists).
- [x] PENDING.md I2: `typedflow/eval/run.py`, a resumable grid runner for g2/g2x/g3/abl. Replay-only unless `--allow-live`; test split needs the `v1-freeze` tag at HEAD; refuses a dirty tree, mixed splits, duplicate conditions, and the wrong model for g2x. Stub-tested only; no live model has run.
- [ ] Waiting on Raahim for live Ollama results (PENDING.md L1-L8, then D1 dev pilots) on both models before the ceiling check and `g1`.
- [ ] Sherpa upstream PRs: #1 (`explicit_transitions` fix) and #2 (`sm_spec.py`) are ready in the fork; #3 needs `GuardedPolicy` ported from `typedflow/runtime/policy.py`; S1 (import-time NLTK download).
- [x] `g1` grid in `eval/run.py --exp g1` (B0, G1-A, G1-A-dag, G1-B-dag, E0 plus matched-attempt G1-U2/G1-V2 from `experiments/gap1.py`: shared first graph, exactly one second attempt, no format repair, first contract-valid candidate wins). Stub-tested only; per-model count is now 60 tasks x 7 systems x 3 reps = 1,260, so 2,520 for both models (recalculate before freeze).
- [ ] `base` runs (M0, M1, R-S, R-L), representation analysis.

## Testing
`.venv/bin/pytest` -> 479 passing, 1 skipped (optional Streamlit UI). Install the local Sherpa fork (`uv pip install -e ../sherpa/src`) or the runtime tests are skipped.

## Notes
- Python env: `uv venv --python 3.11 .venv && uv pip install -e ".[dev]"`
- `typedflow-baseline/` is Phase 1 evidence; never modify.


# Raahim (`dev-raahim`) — add your progress here

## Stop handoff — 7 November 2026

Shortened held-out batch complete: 420 observations, exact replay for all 420, zero fresh inference in replay and zero generated-record contract errors. Forty invalid observations remain. Updated IEEE draft is eight pages with 26 references. No active experiments or paid DeepSeek inference. See docs/STOP_HANDOFF_20261107.md for limitations and next-person steps. Integration into main is explicitly authorized by the user; phase2-final and Turnitin remain outstanding.


## Submission preparation — 7 November 2026

- Replaced obsolete Phase 1 root README with implemented Phase 2 setup, architecture, reproduction links, current results and an honest gap-resolution table.
- Added course E1–E6 evidence audit, corrected 11:55 PM deadline and remaining release/Turnitin/experiment obligations.
- Added deterministic CPU-only submission export: baseline/generation/Track A CSVs, multi-label validation frequencies, source SHA-256 inventory and an explicitly unreviewed baseline case queue. Export preserves original observations.
- Prepared IEEEtran review draft using saved evidence, 26 verified cited references and confirmed member metadata. It preserves negative findings and identifies missing frozen/repeated evaluation; it is not a final-submission declaration.
- No prompts/runtime/task data changed; no fresh inference, paid calls, final tag or main merge. Existing recorded regression remains 682 passed / 1 optional plotting skip.


## 2026-11-07 follow-up (dev-informed)

- Explicit repair JSON fields; compact schema feedback; full small spec with
  neighborhood IDs instead of duplicated graph content. Acceptance rules,
  schema, task data, attempt limits and canonical model profiles unchanged.
- Reject incompatible source/profile/task/condition rows before resuming a grid;
  verify refusal leaves evidence untouched and makes no inference calls.
- Controlled 4B/8B repair attempts retain invalid semantic patches and budget
  stopping. A separate 512-output repair profile still fails. Retry/fallback and
  zero-budget safety pass; L6/L8 remain open. Final controlled outcomes and both
  final-source partial generation rows replay offline with zero fresh inference.
- 3,000-token generation diagnostics interrupted by RAM guards (0.85 and 1.99 GiB);
  no complete comparison or model promotion claimed. Final suite: 618 passed.
- Delivered `docs/RECOVERY_FOLLOWUP_20261107.md` and
  `docs/FREEZE_DECISIONS_RAAHIM.md`; F1–F6 remain team review gates.
- 2026-11-07 bounded dev batch recorded: both 105-row g1 grids, g2/g3/abl/g2x small pilots (30/15/6/30), controlled live/replayed recovery and real context-overflow rejection. Strict corrected primary replay changed 14 DAG controls and preserved the other 91 outcomes/versions/usage; secondary replay preserved all 105. Zero fresh inference in verified replays. Both models still have 15 provider-invalid rows; formal g1 summaries blocked. E0 and G1-V2 each answered 1/15 tasks on both profiles. Retry/fallback/zero-budget controls passed; real drift proposal used invalid `patch_operations`, then budget stopped recovery, so local-patch and supervised gates remain open. Full offline suite: **615 passed, none skipped**. See `docs/DEV_VALIDATION_20261107.md`; no held-out runs, paid calls, role promotion, freeze tag or main merge.
- Full primary dev grid saved 105 rows (10 oracle passes overall); 15 provider-invalid rows retained (11 output-length endings, 4 token-repeat HTTP 500 errors). Audit: 0 contract errors, 15 warnings; formal tables blocked rather than dropping rows. Three thermal pauses at 86.72/86.56/86.06 C; hardware-only pre-request pacing then held sampled peak to 82.88 C. Source raw evidence remains intact.
- Secondary 8,192-context viability checkpoint: 21 rows, 0 provider-invalid, 3 oracle passes overall, sampled peak 77.06 C, no memory-guard stop. Separate profile; canonical config unchanged.
- Audit found a pre-existing protocol defect: B0 and G1-A-dag used the same initial-plan key despite distinct prompt templates. Added template identity to the pool key and corrected existing generation-policy metadata (DAG prompt name; matched-attempt zero format repair/one second attempt). Ten focused tests pass. Historical raw grids are retained as pre-fix evidence; corrected DAG controls can reuse the exact first responses already cached for G1-B-dag. Corrected-source grids/replay remain in progress; no freeze or research claims.
- Revision 2 (`results/devbatch_20261106/r2-g1`) completed 21 rows, audit 0 errors, peak 81.06 C. G1-B-dag remained 3/3 but E0 and G1-V2 fell from 1/3 to 0/3. Reverted the added self-check paragraph, selecting revision 1 hints for full-dev measurement. This is a dev-informed rollback, not a third newly tuned prompt. Both pilot datasets retained. Added a separately labelled manual-plan/live-recovery acceptance frontend; offline recording checks exercised retry/fallback and explicit model cache misses.
- Dev revision 1 live pilot: `results/devbatch_20261106/r1-g1`, 21 rows, audit 0 errors, 0 invalid experiment rows; G1-B-dag 3/3, E0 and G1-V2 each 1/3 oracle success. Full offline suite 604 passed, none skipped (then decimal GPU parsing fix: 5 focused tests passed). Peak GPU 80.28 C. Revision 2 adds a compact prompt self-check for speculative branches/loops, transition endpoints and pre-action guard semantics; based only on revision 1 dev failures. User raised the subsequent-run cutoff to 86 C; 2 GiB memory guard retained. No more prompt tuning after revision 2.
- 2026-11-06 dev-validation batch in progress: installed pinned Sherpa/dev/inspector dependencies; model digests match, D: storage verified. Revision 1 adds central rendered logic hints only (saved dev-plan validity/codes unchanged). GPU guard now refuses/terminates below 2 GiB available physical RAM, with 58/83 C defaults. Focused checks: 12 passed. Integrated baseline: 603 passed, one Windows assembly CRLF-only conflict identified and corrected; full rerun pending. No new live outcomes claimed yet.
- [x] Offline condition summaries/CSV with task-cluster success CIs, and seeded domain-stratified failure review bundles with blank human labels. Specialised hypothesis tables/plots and real experiment results remain pending.
- [x] Track A foundations: checked official frozen source; S0 official two-shot prompt constructor, S1 structural validation/one regeneration, frozen-input checksum verification and official scorer export/invocation. All 50 function-calling task tool lists parse from inputs. Live model/scorer runs still pending. See `docs/TRACK_A.md` for B0 differences and remaining prerequisites.
- [x] Metrics and paired statistics: conditional recovery/abstention denominators, unsafe completion, cost and realised-fault totals; task-cluster bootstrap (10,000, seed 4015), exact McNemar on three-repetition majority outcomes. Real run integration remains pending.
- [x] Runtime-independent oracle: answer schemas, all five compare modes, terminal expectations and exact final side effects. Abstention requires no answer; answer schemas apply only to answer tasks. Integration with the real runtime remains pending.
- [x] Shared task-builder CLI for product/CRM, deterministic outputs and count checks. Scheduling is an explicit pending dependency; requesting it fails before writing any files.
- [x] Five hand-authored product TFSMs with sanity tests against independent reference answers. Infeasible tasks reject forbidden capabilities and have a valid abstention control. Tests use the existing test-only interpreter, not a claimed Sherpa runtime.
- [x] Product templates and independent reference solvers: difficulty/branch coverage, deterministic split builder, two capability-missing infeasible tests; no model tuning on test tasks.
- [x] Product tools: deterministic fixtures, legacy tool migration into the new package, structured search/detail/reviews/stock/currency tools, decoy, alternates, drift contracts, and input/contract tests. Phase 1 files unchanged.
- [x] Pre-freeze configuration: two pinned local Qwen profiles, paid APIs off, sequential model execution; matched-attempt Gap 1 control specified in `docs/EXPERIMENT_AMENDMENTS.md` (implementation pending coordination).
- [x] Isolated `dev-raahim` worktree created from `c106938`; old modified checkout and Phase 1 evidence retained.
- [ ] Sherpa fork admin: team fork/shared owner decision (current fork: `basitkhvn/sherpa`)
- [x] Product domain: migrate 4 baseline tools, add `search_products`, `get_product`, `get_reviews`, `check_stock`, `convert_currency` (+ alternates for 2, decoy tool), fixtures, 5 templates with reference solvers (follow `typedflow/tasks/templates/crm_*.py`)
- [x] Manual SMs for product (`typedflow/baselines/manual/`, follow CRM files)
- [ ] `typedflow/tasks/build_tasks.py` (all domains; CRM builder exists as a model: `crm_builder.py`)
- [ ] Track A: WorfBench S0 pipeline, official WorfEval run (record commit, matching model/threshold), `validator/worfbench.py`, S1
- [ ] Baselines R-S (Sherpa ReactPolicy) and R-L (LangGraph)
- [ ] `eval/` run.py, systems.py, metrics.py, stats.py, tables.py, oracle.py, failure_sampler.py
- [x] Check `generator/prompts/b0_dag.md` against the official WorfBench prompt (differences recorded in `docs/TRACK_A.md`; prompt changes need freeze coordination)
- [ ] Runs: Track A, `base`

# Moiz (`dev-moiz`) — add your progress here

### Mermaid and browser upload follow-up — 2026-11-07

- Started clean at `b1f5ed5` on `dev-moiz`. Added native offline Mermaid diagrams,
  expandable Graphviz alternative and retained copyable source. Inspector minimum
  Streamlit is now 1.67, matching the installed/bundled renderer. U3 closed.
- Real-browser malformed-file upload now verified: expected parsing error, no
  crash. Mermaid desktop 1280×900 and narrow 390×844 screenshots saved under
  `results/mermaid_review_20261107/`. Prior successful JSON/JSONL upload/selection
  evidence remains valid; browser upload follow-up closed.
- U2 second-browser/physical-device check remains inaccessible. R1 hosted result
  still inaccessible: browser is signed out and repository Actions returns 404.
  No model use, push, dispatch or Git writes. Details: `docs/MERMAID_REVIEW_20261107.md`.
- Final inspector/upload/pilot/import regression: **24 passed**, no skips or
  warnings. Local server stopped and temporary viewport override reset.


### Hosted CI follow-up — 2026-11-07

- Diagnosed user-supplied run #29: inspector passed; core failed only the scripted
  pilot provenance check (648 passed, 2 optional skips). The assembler assumed
  `../sherpa`; hosted installation has the package without that sibling checkout.
- Reused canonical installed-package provenance and added installed-pin/hash
  assertions to the pilot integration test. Strict provenance comparison retained.
  Focused pilot/runner/no-download import regression: **11 passed, 2 upstream
  docstring warnings**. R1 still needs a hosted rerun after this fix.
- No model use, staging, commits, pushes or workflow dispatch. Existing evidence
  and caches preserved; no `.gitignore` update needed.

### Current update — 2026-11-07 pending browser/setup steps 1–2

- Started clean on `dev-moiz` at `74ffb93`. Real in-app browser uploads passed
  for saved single JSON and multi-run JSONL, including selecting the rejected run
  and verifying `approval_rejected`, null output and version 0. Browser automation
  then lost its connection: malformed-upload browser follow-up and fresh screenshots
  are not claimed. Other-browser/physical-device checks remain unavailable (U2).
- Explained Mermaid's presentation requirement; kept Graphviz previews plus
  Mermaid source pending an explicit presentation decision (U3). No layout or
  renderer defect was demonstrated; no speculative UI rewrite.
- Created a fresh isolated Python 3.13.12 environment with no inherited project
  dependencies and installed `.[dev,sherpa,inspector,analysis]`: exact pinned Git
  Sherpa and tzdata included. All 130 packages pass dependency compatibility checks.
  All 7 focused Streamlit/no-download import tests passed in that environment.
  Full fresh-environment regression: **656 passed, no skips, 2 Sherpa docstring
  escape warnings**. Test logs are saved alongside the dependency inventory.
- Hosted CI remains unverified (R1): unauthenticated read-only Actions request
  returned 404, not a job result. No workflow dispatch or push. Review details,
  commands and final regression outcome: `docs/PENDING_UI_SETUP_20261107.md`;
  resolved package inventory: `results/pending_ui_setup_20261107/dependencies.txt`.
- Existing results/caches preserved; no model downloads/inference, policy changes,
  staging, commits, pushes, merges, tags or PRs. No `.gitignore` change needed:
  environment/cache/upload scratch is already ignored under `tmp/`.

### Current update — 2026-11-07 remaining-work Phase 4 only

- Started clean on `dev-moiz` at `8b7f324`. Reused the canonical runner, audit,
  metrics/statistics and reporting stack. Added `eval/gaps.py` through the existing
  tables CLI (`--gap-analysis`), leaving normal table behavior unchanged. No
  alternate experiment runner, model tuning or policy change.
- Reports include per-condition/domain/difficulty/branch/model summaries,
  recoverable-fault denominators and realised event counts, abstention, observed
  recovery counts, token/tool cost frontiers and five labelled standalone SVG/PNG
  figures. A1–A3 remain open for actual frozen findings. Missing recovery remains
  undefined/unobserved, not zero-cost success; the current dev G2 frontier is
  explicitly empty and its one-repetition H2/H3 comparisons are not assessed.
- Paired inference checks tasks/reps 0/1/2, profile/source/initial plan and relevant
  policies before shared 10,000-resample seed-4015 task bootstrap and majority
  McNemar. H2 tests ≥15 pp success gain and ≥.5 recovery; H3 tests success within
  5 pp and ≥20% recovery-token or tool-call reduction. Raw effects/CIs and unknown
  denominators are retained; threshold diagnostics alone do not assign formal
  gap-resolution labels. Frozen mode needs a reviewed complete-grid manifest and
  exact 60-task/20-per-domain/three-rep identities, clean provenance and profiles.
- Strict reports keep all rows/audit findings and block invalid/unknown usage,
  altered identities, mixed profiles/source, Track A/g1 input, replay/effective
  duplicates and incomplete frozen data. Partial failures are never labelled
  complete. Explicit equivalent G2 cap-2 sweep projection does not add samples;
  E3 10/60/40000 cannot be reused as TF cap 10/20/4000.
- Fixed a readiness gap: runner resume now fingerprints the entire planned run-ID
  set and refuses changed/extended profile/task/condition/repetition sets before
  writes/provider access. Same-grid interruption resumes; legacy manifests need
  fresh destinations. Regression also found the legacy assembler's stale-ref
  conflict with updated tables: integrated checkouts now preserve current files
  and disclose reference/copied hashes instead of overwriting or rejecting them.
- Saved 81 explicitly fabricated synthetic fixture rows/reports and a separate
  descriptive analysis of the unchanged 30-row recorded G2 dev pilot at
  `results/gap_analysis_preparation_20261107/`, with input inventory hashes.
  Plots are visibly labelled SYNTHETIC or DEV; no new model observations or
  held-out evaluation. Original records/caches and Phase 1 evidence preserved.
- Verification: **649 full core tests passed, 2 optional modules skipped**
  (UI/plot extras absent from the ordinary Python 3.13 test path); **1 actual
  plotting test passed separately** with scratch Matplotlib dependencies. Final
  targeted report/runner/condition guards: **30 passed**; legacy assembly/report/
  resume integration: **25 passed**. Plots inspected, including the explicitly
  unobserved dev frontier. The initial regression's stale-ref assembly failure
  was corrected and the full suite passed on rerun.
- `docs/GAP_ANALYSIS_READINESS_20261107.md` supplies evidence inventory, exact
  future guarded grid/cache-replay/audit/report commands, current config/CLI
  limits and a manual R2/R3 cache-publication plan. Default G3 CLI runs all five
  caps (900); 720 additional needs approved cap selection/reuse, not a fictitious
  `--caps` flag. Frozen provider-error reconstruction is not claimed by dev-only
  replay tools. A4 human labels, A5 separate v2, A6 student paper/viva and A7
  submission remain human/team tasks; no new assignments were made.
- No models downloaded/called, paid APIs, held-out tuning, altered policies,
  staging, commits, pushes, merges, tags or publication. Optional plotting packages
  installed only under ignored scratch; runtime timezone/profile pins unchanged.
  `.gitignore` needs no update: generated reports/plots are reviewable evidence.
  L6/L8, F1–F6, full experiments, valid A1–A3 conclusions, hosted CI and final
  clean-clone reproduction remain pending. Stop at Phase 4.


### Current update — 2026-11-07 remaining-work Phase 3 only

- Started clean on `dev-moiz` at `35b9d06`. Inspected existing inspector, saved
  recovery evidence, dependency pin and CI workflow before edits. Fixed the
  demonstrated load failure for current acceptance/diagnosis records nested
  under `runtime`; normalization preserves metadata/oracle outcomes and leaves
  files unchanged. Viewer identifies case names, offline replays and acceptance
  status, retaining failed live-model results as failures.
- In-app browser checks at **1280×900** and **390×844** passed: side-by-side
  desktop/stacked narrow versions, diagrams/Mermaid source, validation/diffs,
  scrolling, approved/rejected scripted demo, current failed-patch replay labels
  and missing-file error. No responsive layout defect was found, so no CSS rewrite.
  Screenshots saved under `results/inspector_review_20261107/`. No second desktop
  browser was available; physical-device/browser-upload checks remain unclaimed.
- Direct fresh-process real-Sherpa imports passed with downloads/connections
  forbidden at the reviewed `679f4fa` pin. Removed redundant production NLTK
  suppression from interactive CLI, evaluator and dev pilot, retaining accurate
  pilot metadata. Historical test-local patches were not mass-edited.
- **76 focused tests passed; 630 full core tests passed, 1 optional Streamlit
  module skipped** in ordinary Python 3.13. **All 6 actual Streamlit AppTest checks
  passed separately**, including uploads, long/inert text, multiple runs and
  current wrappers. Windows asyncio checks ran outside the sandbox; no providers
  were called. Commands and evidence: `docs/INSPECTOR_SETUP_REVIEW_20261107.md`.
- Built/installed a scratch source copy as typedflow 0.2.0, then used **Python
  3.13.12** with existing pinned dependencies and actual Sherpa to verify installed
  package imports, manual runtime output `{"count":4}` and failed-record loading.
  The no-isolation build initially lacked wheel tooling; an isolated build with
  build tooling only succeeded. This is not a clean-clone dependency install or
  evidence of Sherpa compatibility with the system Python 3.14 builder.
- Reviewed the existing Python 3.12 GitHub workflow; added pipefail so pytest
  failures cannot be masked by tee. Hosted CI was not triggered/verified. U2/R1
  remain partially open; U3 is still the reviewer's Graphviz+Mermaid-source versus
  rendered-Mermaid decision. No renderer change was authorized or implemented.
- Updated practical demo/setup documentation and pending IDs. No model downloads,
  live inference, experimental policy changes, staging, commits, pushes, merges,
  tags or PRs. Phase 4 was not started. Temporary loopback server stopped and
  viewport reset. `.gitignore` needs no update: build/test scratch is in `tmp/`;
  screenshots are intentional review evidence. L6/L8 and freeze gates remain open.


### Current update — 2026-11-07 remaining-work Phase 2 only

- Started clean on `dev-moiz` at `4e5fa85`, containing the committed Phase 1
  diagnostics. Reused the existing `tools/live_dev_acceptance.py`, real pinned
  Sherpa, canonical models config and recorded Nov 7 failures; no new harness.
- Hardened the acceptance boundary: explicit `--allow-live`, mutually exclusive
  offline mode, existing-cache/fresh-output guards, dev-only task metadata,
  source task/profile/spec/budget/schedule validation, and exact source request
  matching. Missing replan frames cannot fall back to an unrelated cached response;
  unconsumed observations also fail. Replay checks state/belief/store, faults,
  versions/decisions, original logical usage and zero fresh inference. Positive
  patch/rejection gates now explicitly require the matching approval choice/reason.
- All five final-source compact-context cases replayed from a copied cache with
  provider access forbidden. Retry/fallback/zero-budget safety passed; both drift
  acceptance cases still failed (no valid patch reached approval). Saved derived
  replay evidence at `results/recovery_acceptance_preparation_20261107/` includes
  source/script hashes and no new inference. The 512-output source profile was
  reconstructed only in scratch for exact replay, never promoted to canonical.
- **45 focused tests passed**, covering acceptance tool, source/replan matching,
  existing real-Sherpa supervision gates/EOF/errors, write audit and Phase 1
  refusal diagnostics. The matching replan-frame test is scripted contract
  evidence, not a successful live replan claim. Existing runtime regression
  coverage exercises actual replan behavior and refusal after writes.
- Full offline regression: **628 passed, 1 optional Streamlit module skipped**
  (inspector extra absent in this Python 3.13 environment). Command:
  `tmp/python313/python.exe -m pytest -q --basetemp tmp/nov7-phase2-regression`,
  with plugin autoload and bytecode disabled; ran outside the Windows asyncio
  sandbox restriction. No skipped UI result is claimed as verified in this phase.
- `docs/RECOVERY_ACCEPTANCE_REVIEW_20261107.md` records F1–F5, secondary context
  and S2 alternatives, required code/test changes, actual audited task writes and
  a five-case future live command with canonical qwen35 config and existing
  58 C launch / 86 C stop / 2 GiB RAM guards. No option was selected for the team;
  trusted writes remain create_ticket/escalate_ticket/book_meeting by function
  identity, with unsafe rewind/changed writes/post-write replan still refused.
- L6/L8 stay pending on an available model host, with separate authorization.
  No live inference, model downloads, policy/budget/profile changes or held-out
  tuning. No staging, commits, pushes, merges, tags or PRs. Phase 3 was not started.
  `.gitignore` needs no update: scratch is ignored and derived evidence is visible.


### Current update — 2026-11-07 remaining-work Phase 1 only

- Clean `dev-moiz` baseline `2a18f5c`; actual sibling Sherpa matches the reviewed
  `679f4fa` pin. Used supported scratch Python 3.13. Reviewed current code, Nov 7
  validation/follow-up/freeze packet and original saved refusal. No behavioral
  defect was demonstrated in the investigated rejection/budget path.
- Added only missing diagnostics: `cost.recovery_preflights` records estimated
  input, effective output reserve, actual tokens already used, remaining tokens,
  call count and allowed/refused reason. No estimator, prompts, validators,
  budgets, write trust, experimental policies or canonical profiles changed.
- Exact offline reconstruction of the compact-context failure preserves its
  decisions, versions and logical usage: producer-key edit triggers V045; state
  remains s1/version 0; 1,759 actual tokens leave 2,241. Next estimate is
  2,366 + 512 reserve = 2,878, correctly refused before a second provider call.
  Original source/cache untouched; a copy was used for replay. See
  `docs/RECOVERY_DIAGNOSIS_20261107.md` and derived snapshot under
  `results/recovery_diagnosis_20261107/`.
- Baseline focused recovery/adapter/audit/integration: **103 passed**. Added
  **6 passing** focused cases for exact second-call boundary, profile reserve,
  invalid producer/invented-argument rejection, valid consumer repair, retained
  belief/version/write safety, unknown usage and recorded offline failure replay.
- L6/L8 remain pending on an available model host; this machine has no models.
  No model downloads, live inference, paid APIs or held-out tuning. No staging,
  commits, pushes, merges, tags or PRs. Phase 2 was not started. `.gitignore`
  needs no update: scratch is under ignored `tmp/`, evidence remains reviewable.
- Final regression: **619 passed, 1 optional Streamlit module skipped** in this
  Python 3.13 environment (inspector extra is not installed on this interpreter).
  All six new real-Sherpa tests also passed on confirmation. The earlier recorded
  618/no-skip total used a different dependency setup; no skipped UI claim is
  presented as verified here. Full command: `tmp/python313/python.exe -m pytest
  -q --basetemp tmp/nov7-phase1-regression` with plugin autoload/bytecode disabled.

- [x] Phase 0: confirmed a clean `dev-moiz` checkout at `c106938` (same as `main`) and read the approved amendments, profiles and integration notes from local `origin/dev-raahim` at `64e965c` without switching branches. The sibling Sherpa checkout's `main` ref matches the `d51caa2` pin; Sherpa is not installed in this Python environment and is not needed for Phase 1.
- [x] Phase 1 implementation and stub verification: native Ollama adapter compatible with `generator/llm_protocol.py`, JSON by default and explicit `mode="text"` for Track A. Uses Qwen3.5 4B (`qwen3.5:4b`, primary, 8,192 context) and Qwen3 8B (`qwen3:8b`, secondary, 4,096 context), both Q4_K_M. On an inference miss it checks the configured server version, digest and quantization before chat; it passes `think=false`, `truncate=false`, `shift=false`, temperature 0, a 1,500-token output cap and seed `4015 + rep`. Requests are synchronous and `keep_alive=0` requests unloading after each call; chat wall time includes model load.
- [x] SQLite stores normally finished responses and original usage. Offline misses fail explicitly. Repetition, mode, model/settings and optional `cache_scope` isolate requests; use the default scope and the same purpose to share the first generation across diagnostic arms. `adapter.calls` and `result.usage` expose purpose, model identity, token counts, chat latency, cache hit and zero API charges. Missing counts are `None` in usage records; legacy `LLMResult` numeric fields use zero when a count is missing. Filter out cache hits to total new inference. Electricity and hardware costs are unmeasured.
- [ ] Live compatibility: no model was available or contacted. Pending: run the sequential smoke checks below for both models, then measure representative dev prompt fit before freeze, especially at 4,096 context. The canonical `configs/models.yaml` still lives on Raahim's ref; there is no duplicate tracked config on this branch.
- [x] Phase 5 scheduling: typed local tools/fixtures, three alternates and decoy, five templates/reference solvers, 25 tasks and five manual TFSMs. Real Sherpa checks pass; the unchanged shared builder/oracle also pass in a disposable three-domain source assembly. Reviewed branch integration remains pending below.
- [x] Phase 2: compiler `compiler/tfsm_to_sherpa.py`, strict refs/guards, `runtime/policy.py` (GuardedPolicy), `runtime/agent.py` (TypedFlowAgent). Real pinned Sherpa execution verified; see the Phase 2 entry below. Fault injection, monitoring and repair remain later phases.
- [x] Phase 3 implementation and acceptance: deterministic fault injector (`runtime/faults.py`) and structured monitor (`runtime/monitor.py`), integrated with real Sherpa actions. See the Phase 3 verification and pending freeze decisions below.
- [x] Phase 4 implementation and stubbed acceptance: repair controller, all six patch ops, validated versioning/hot swap, invalidation/resume, run-wide budgets and conservative write replay (`repair/`). Real Sherpa execution verified; live model quality and experiment integration remain pending below.
- [x] Phase 7 implementation and offline acceptance: supervised CLI, recorded JSON/JSONL inspection, optional Streamlit viewer and reproducible drift demo. Real Sherpa approval/rejection and actual Streamlit headless/desktop checks passed; live local-model checks remain pending below.
- [ ] Runs: `g2`, `g3`, `abl`
- [x] Phase 6 adapter and stubbed dev integration: E0/E1/E3/TF plus B0/ablations, g2/g3/abl/g2x conditions, joined generation/recovery provenance and usage, unchanged team oracle/reporting in isolated source assembly, saved dev pilots and offline replay. Live compatibility, wall-time estimates and full frozen runs remain pending; the Runs checkbox above is intentionally unchecked.

### Phase 0 and Phase 1 verification

Python 3.14.3 with Pydantic and jsonschema installed. Pytest was added to ignored `tmp/phase1-test-deps` for these checks; the first two environment settings below reproduce this session's test setup.

```powershell
$env:PYTHONPATH = (Resolve-Path tmp/phase1-test-deps).Path
python -m pytest -q --basetemp tmp/phase1-baseline-pytest # before edits: 89 passed
$env:PYTEST_DISABLE_PLUGIN_AUTOLOAD = '1'
python -m pytest -q tests/test_ollama_adapter.py --basetemp tmp/phase1-focused-final # 22 passed
python -m pytest -q --basetemp tmp/phase1-suite-final # 111 passed, including the 89 existing tests
Push-Location typedflow-baseline
$env:PYTHONDONTWRITEBYTECODE = '1'
python -m unittest discover -s tests -v # 4 passed
Pop-Location
```

The stubbed generator exercised initial generation, format repair and validation-guided regeneration, then reproduced the result from SQLite without invoking the transport. The stub also exercised both profiles, explicit text mode, error propagation and cache isolation. No live benchmark results were produced.

### Pending local smoke checks (PowerShell, from the repo root)

After both pinned models and the Ollama server version from the profiles are available, run these commands in order. Each command makes one uncached chat and prints the response and usage after checking them.

```powershell
New-Item -ItemType Directory -Force tmp | Out-Null
git show origin/dev-raahim:configs/models.yaml | Set-Content -LiteralPath tmp/phase1-models.yaml -Encoding utf8
python -m typedflow.llm.smoke --config tmp/phase1-models.yaml --profile qwen35
python -m typedflow.llm.smoke --config tmp/phase1-models.yaml --profile qwen3
```

For the separate live text-mode check used by Track A:

```powershell
python -m typedflow.llm.smoke --config tmp/phase1-models.yaml --profile qwen35 --mode text
python -m typedflow.llm.smoke --config tmp/phase1-models.yaml --profile qwen3 --mode text
```

### Phase 2 — compiler and real Sherpa execution

- Started from clean `dev-moiz` at `77288b3` (Moiz's Phase 1 commit); sibling Sherpa `main` ref matches `d51caa2c50f98d70acab472951d7f2b0065fbd47`. No branch switching, staging, commits, pushes, merges or PRs in this session. Phase 1 code and evidence preserved.
- Compiles TFSM declarations to actual Sherpa `BaseAction` callbacks, `Belief` and `SherpaStateMachine` events. Binds constants and `input.*`/output refs, including list indices. Evaluates declared guards with short circuiting. A `BasePolicy` subclass selects the first enabled exact-source transition; it avoids upstream `get_actions` prefix matching and eager evaluation of later guards.
- A `BaseAgent` subclass runs both TFSM and the existing compiled DAG path. Supports initial terminals, actionless transitions and empty-DAG abstention. Runtime permissions, task/tool schemas, step/visit limits and reference checks apply independently of the optional static validator. Failed callbacks leave the native state at the source and publish no invalid tool output. Results expose terminal/output, state, failure reason, trace, belief and final store snapshots; success is independent of oracle correctness.
- Fresh belief/machine/counters for each run; a lock serializes runs around the global catalog store. A failed write may already have changed that store before output validation; the snapshot preserves this fact. Rollback/retry/repair and safe replay are later-phase work.
- Verification: **38 focused tests passed using the real pinned Sherpa source**, including all five manual CRM dev workflows (exact answers and final ticket/meeting side effects), a stub-generated TFSM, a DAG, both guard branches, all operators/combinators, limits/dead ends, permission/input/output errors, failed write handling, interleaved machine isolation and repeated runs. **149 root tests passed**, including the existing 111. The generation stub is not live model evidence; no models or paid APIs were called.
- Used Python 3.13.12 with minimal runtime import/test dependencies under ignored `tmp/`; the installed Python 3.14 is excluded by Sherpa. Source loaded directly from the pinned sibling checkout, without changing it. Reproduction and API usage: `docs/SHERPA_RUNTIME.md`.

```powershell
$env:PYTEST_DISABLE_PLUGIN_AUTOLOAD = '1'
$env:PYTHONDONTWRITEBYTECODE = '1'
tmp/python313/python.exe -m pytest -q tests/test_sherpa_runtime.py --basetemp tmp/phase2-focused-final # 38 passed
tmp/python313/python.exe -m pytest -q --basetemp tmp/phase2-suite-final # 149 passed
```

The Windows asyncio test initially hung in the sandbox's internal socket-pair creation; both final commands passed outside the sandbox. The pinned fork eagerly imports a citation validator that calls `nltk.download("punkt_tab")`; its first attempted fetch failed, and tests subsequently suppressed only that unused download during import. No runtime classes were mocked. Follow-up for the Sherpa owner: remove the import-time download or explicitly provision the optional citation resource; production imports can still attempt it. The sibling source remains unchanged.

Pending integration checks: live local-model generation through this runtime (Phase 1 smoke checks remain pending), and Raahim's oracle/run-writer integration when that code is integrated. The Phase 2 real-runtime acceptance checks above passed; fault injection, drift recovery, repair/budgets and experiment grids belong to later phases.

### Phase 3 — deterministic fault injection and monitoring

- Started from a clean `dev-moiz` at `c67dca8` (Moiz's Phase 2 commit). Kept Phase 1 code/evidence and existing Phase 2 tests intact. No staging, commits, pushes, branch changes, merges or PRs in this session.
- Added the run-local SHA-256 schedule over namespace, seed, task ID, repetition, tool and 1-based per-tool invocation index. Defaults to seed 4015 and zero faults. Uses distinct `fault`/`class` hashes, compact UTF-8 JSON encoding and the documented class order. Byte-level test vectors and system-independent pairing are verified. The first persistent class wins on a tool; subsequent invocations log reapplication with its original `trigger_k`.
- Implemented timeout, malformed output, persistent schema drift, unavailable tool and persistent error using catalog exceptions, drift metadata and alternates. Logs realised effects separately from unsupported/rejected targets. Run results include invocation counts/records, effective schedule configuration and conditional recoverability (`None` with no realised fault or an unsupported target).
- Added `FailureRecord` and declared-versus-live output validation. Declared-invalid/live-valid output is classified as drift; output invalid under both schemas is malformed. Tool errors, refs, dead ends, limits and externally supplied budget-exhaustion errors also have structured handoff records. No budget/controller behavior was implemented. Failed native actions retain their source state and never publish invalid output.
- Captures write-tool store snapshots before and after a failure. Verified that injected malformed output can follow an actual CRM ticket write; an explicit retry through the same monitor respects the tool's existing idempotency and creates no duplicate. This does not establish general replay safety or automatic recovery, which remain Phase 4.
- **52 focused Phase 3 tests passed; 201 root tests passed; 4 archived baseline unittest tests passed.** Includes all five CRM dev workflows unchanged at zero faults, deterministic schedule/repetition/isolation checks, all five fault effects, transient/persistent behavior and attribution, real Sherpa acceptance with scripted drift and transient failures at the intended transitions, real hash-driven faults in the native engine, and unsupported-target rejection. Labeled scripted acceptance JSON is saved beneath `tmp/phase3-focused-final/`. These are tests, not benchmark runs or live-model evidence.

```powershell
$env:PYTEST_DISABLE_PLUGIN_AUTOLOAD = '1'
$env:PYTHONDONTWRITEBYTECODE = '1'
tmp/python313/python.exe -m pytest -q tests/test_faults.py tests/test_fault_runtime.py --basetemp tmp/phase3-focused-final # 52 passed
tmp/python313/python.exe -m pytest -q --basetemp tmp/phase3-suite-final # 201 passed
Push-Location typedflow-baseline
python -m unittest discover -s tests -v # 4 passed
Pop-Location
```

Used the Phase 2 Python 3.13.12 scratch environment and actual pinned sibling Sherpa source. The final root suite ran outside the sandbox for Windows asyncio's internal socket pair. Tests suppress only the fork's unused NLTK import-time download; no engine classes were mocked. No LLM inference, models or paid APIs were used.

**Pending before freeze:** Raahim/Basit must confirm unsupported drift targets and align the exact schedule encoding, class order and persistence precedence across systems. Current defensive behavior fails explicitly without resampling or inventing a schema; records `faults_rejected`, `experiment_valid=False` and no fabricated realised fault. This is an interim safeguard, not a claim of team agreement. `docs/FAULTS_AND_MONITORING.md` documents the API and choices.

**Pending later integration/testing:** Phase 4 controller recovery and resume with faults/budgets; oracle/run-writer and cross-system schedule integration; product/scheduling domain integration when available; live generation-to-faulted-runtime checks once models are installed. The upstream Sherpa import-time NLTK issue remains as recorded in Phase 2. No full experiment grid was run.

### Phase 4 — repair, versioning, resume and budgets

- Started from clean `dev-moiz` at `166f99d` (Moiz's Phase 3 commit). Preserved Phase 1 evidence/code and existing Phase 2/3 tests. No staging, commits, pushes, merges, branch changes or PRs in this session.
- Added the JSON repair schema and pure `replace_action`, `replace_arg`, `set_guard`, `add_state`, `add_transition` and `remove_transition` operations. Candidates are applied to copies, validated against task permissions and per-tool live schemas, and compiled into a new actual Sherpa machine before installation. One validation-guided second model proposal is allowed within budget; failed proposals retain evidence while leaving the active spec intact.
- Added opt-in no-repair, fixed retry/fallback and model-directed policies in the shared execution loop. Retry and compatible declared fallback make no LLM call. Model patch/replan/abstain decisions are parsed as data. Context contains the failure, relevant producer/downstream neighborhood, live schemas/alternates, last five trace events and remaining allowance; full specs are limited to 4,000 compact characters. Duplicate current failure records in history reference the full failure object. Failure-history ablation omits only history. Expected answers and solvers are not passed to the controller/replanner.
- Patches invalidate changed/removed outputs and descendants and resume at the earliest affected executed step, preserving unaffected belief. Replans retain inputs only. Tool counters, active persistent faults, failures, write ledger, transition-attempt/visit limits and budget survive both paths. Initial safety ceilings cannot be enlarged/reset by a replacement spec. Results log versions/diffs/reports, decisions/rejections, purpose-specific usage/cache hits, actual recomputation and runtime cost totals.
- Added `configs/budgets.yaml`: TF = 2 recovery LLM calls / 20 tool attempts / 4,000 recovery tokens; E3 = 10 / 60 / 40,000. Caps 0/1/2/4/10 override only the call cap. Calls count before invocation; tool/estimated-token preflights happen before use; actual usage (including overruns) is retained. Missing usage or an actual overrun stops further recovery. Offline replay uses original logical usage and labels cache hits. Runtime cost excludes externally performed initial generation, which the evaluator must join separately.
- Implemented conservative safe replay: default trust is limited to actual CRM idempotent write functions by identity. Repeated writes require unchanged resolved args. Unknown writes cannot be replayed or rewound through, and patches cannot change/remove an already-written action. Replanning after writes abstains pending a domain replay policy. No rollback hides completed side effects. Verified malformed ticket output followed by safe retry leaves exactly the expected one ticket; unsafe/untrusted changed or replanned writes are refused.
- **51 focused Phase 4 tests passed; 252 root tests passed; 4 archived baseline unittest tests passed.** The real Sherpa acceptance test repairs persistent CRM order-list drift using a stubbed proposal, resumes and matches the expected answer; a labeled JSON snapshot is under `tmp/phase4-focused-final/test_live_drift_patch_resume_p0/stubbed-drift-recovery.json`. Additional checks cover all ops, a five-state invalidation example, earliest rewind/recomputation, one guided retry/two rejected proposals, fixed controls, replanning/output rebinding, all zero-fault CRM dev workflows, cap-zero behavior, call/tool/token ceilings, missing usage/provider errors, history ablation, forbidden tools and write safety. A real OllamaAdapter with stub transport plus SQLite verifies offline repair replay and original usage. Default preflight settings also support the small CRM dev stub repair; this is not live tokenizer/model evidence.

```powershell
$env:PYTEST_DISABLE_PLUGIN_AUTOLOAD = '1'
$env:PYTHONDONTWRITEBYTECODE = '1'
tmp/python313/python.exe -m pytest -q tests/test_repair.py tests/test_repair_runtime.py --basetemp tmp/phase4-focused-final # 51 passed
tmp/python313/python.exe -m pytest -q --basetemp tmp/phase4-suite-final # 252 passed
Push-Location typedflow-baseline
python -m unittest discover -s tests -v # 4 passed
Pop-Location
```

Used the existing Python 3.13.12 scratch environment and pinned real Sherpa source. The full suite ran outside the sandbox for the existing Windows asyncio socket-pair test. Only the unused upstream NLTK import downloader was suppressed in tests. No live inference, model downloads or paid APIs were used. API/configuration/semantics are documented in `docs/RECOVERY.md`.

**Pending before freeze:** confirm with the experiment owner that cap zero means zero recovery LLM calls while deterministic retry/fallback remains allowed; retain the Phase 3 pending agreement on unsupported drift targets and shared fault semantics. Explicit no-repair failures remain failures; fixed policy fails after retry/fallback exhaustion; budget/safety exhaustion and model abstention withhold an answer.

**Pending testing/integration:** live model repair/replan quality and exact token/context estimates for both pinned profiles; broader product/scheduling replay policies and workflows; Raahim's oracle/run writer/orchestration (join initial generation provenance/usage with runtime recovery records); full frozen experiments when separately authorized. The upstream import-time NLTK issue remains. No full experiment grid was run; Phase 5 work was not started.

### Phase 5 — scheduling domain and task suite

- Started from clean `dev-moiz` at `08dd4c3` (Moiz's Phase 4 commit). Inspected the scheduling requirements, catalog/store/validator interfaces, shared sampler and local `origin/dev-raahim` at `64e965c`. No staging, commits, pushes, branch changes, merges or PRs in this session. Earlier model/runtime test files and Phase 1 evidence were preserved.
- Added fixture-only timezone/calendar lookup, free-slot intersection, timezone conversion, room availability, booking and meeting lookup, plus a typed `combine_calendars` adapter required by whole-value TFSM refs. Added exactly three alternates and the incompatible `get_calendar_summary` decoy. All eight functional tools declare required-field drift revisions using the existing catalog conventions.
- Fixtures cover eight people, three rooms and November 2–6, 2026, with the project fixed instant. Added pinned runtime dependency `tzdata==2026.1`; rules are loaded directly from the package on every OS. Explicit local/UTC date semantics, minute precision, half-open intervals and canonical timestamps are enforced. DST gaps/folds, invalid offsets, unsupported dates and calendar coverage errors fail explicitly. No host clock or external calendar is used.
- Booking checks room capacity, fixture/current room conflicts and attendee conflicts before its atomic write. Normalized identical requests have a deterministic ID and one stored record; concurrent conflicting bookings have one winner. Returned values are copied. Audited the actual scheduling `book_meeting` function for Phase 4 same-argument idempotent retry by function identity; wrappers remain untrusted and post-write replanning remains refused.
- Added one easy, two medium and two hard templates, with two branching templates. Independent Python solvers do not load a workflow/interpreter; slot expectations do not call the intersection tool. Reused the shared seed-4015 stratum sampler. The standalone/discovery-compatible builder writes **25 tasks: 5 dev, 20 test, 2 infeasible test cases** and restores caller store state after isolated solver execution. The two infeasible booking cases have no allowed write capability. Five parameterized manual TFSMs plus capability-selected abstention controls validate without using expected answers or the feasible flag to select a plan.
- **68 focused Phase 5 tests passed; 320 root tests passed; 4 archived baseline unittest tests passed.** All 25 scheduling cases execute in real pinned Sherpa with exact reference answers/final side effects or correct abstention. Both sampled room-selection branch outcomes are exercised. Checks also cover contracts/drift, three alternates, DST, input/date validation, conflicts/capacity, adjacent intervals, independent references, reproducible files, solver/runtime isolation, simultaneous bookings, guarded empty/no-second-slot/no-room abstention, and malformed-booking recovery without a duplicate write.
- **Three-domain assembled-source sanity check passed:** copied the current package only into disposable test scratch, then added selected unmodified product/shared-builder/oracle files read from the local Raahim ref. The unchanged shared CLI discovery produced **75 tasks / 60 test tasks / 15 manual workflows**, and the unchanged oracle passed **all 75** actual Sherpa manual/control runs, including six capability abstentions. Source/ref hashes and run snapshots are in `tmp/phase5-focused-final/test_shared_builder_and_oracle0/integration-evidence.json`. This is local integration test evidence, not a merged branch, live model result or experiment grid. No competing canonical shared builder was added to this branch.

```powershell
$env:PYTEST_DISABLE_PLUGIN_AUTOLOAD = '1'
$env:PYTHONDONTWRITEBYTECODE = '1'
tmp/python313/python.exe -m pytest -q tests/test_scheduling_tools.py tests/test_scheduling_tasks.py tests/test_scheduling_runtime.py tests/test_scheduling_integration.py --basetemp tmp/phase5-focused-final # 68 passed
tmp/python313/python.exe -m pytest -q --basetemp tmp/phase5-suite-final # 320 passed
Push-Location typedflow-baseline
python -m unittest discover -s tests -v # 4 passed
Pop-Location
```

Reproduction uses `python -m typedflow.tasks.scheduling_builder --out-dir tmp/rebuilt-scheduling` and `python -m typedflow.baselines.manual.build_scheduling --out-dir tmp/rebuilt-scheduling-manual`. API/time/conflict semantics and the eventual shared CLI command are documented in `docs/SCHEDULING.md`. Added only timezone data to the existing scratch Python 3.13 environment; no AI models were downloaded. Tests suppress only the unused Sherpa NLTK import downloader. The full suite ran outside the sandbox for the existing Windows asyncio socket-pair test. No live inference, paid APIs or external calendar calls were made.

**Pending integration:** Moiz/team must integrate the reviewed Raahim product/shared-builder/oracle code before ordinary three-domain CLI use in this checkout; it remains only on the local ref. Scheduling already matches the shared `scheduling_builder.build_all()` discovery interface, verified above without changing Raahim's code. Run-writer/experiment orchestration is Phase 6.

**Pending testing/decisions:** live dev generation, prompt-size/model compatibility and ceiling checks for both planned local profiles; broader fault/repair/budget grids and cross-domain recovery in Phase 6; pre-freeze cap-zero and fault-policy agreement; the existing upstream import-time NLTK issue. Booking replay beyond the audited same-argument idempotent case remains conservative. Test cases were used for required deterministic manual/solver sanity, not model tuning. Phase 6 work was not started.

### Phase 6 — evaluation integration and stubbed dev pilots

- Started from clean `dev-moiz` at `d6aadbcf557ea5c32444d21631873cece80a0684`; verified the local team ref `64e965c` and pinned sibling Sherpa `d51caa2`. Read the handoff, CONTEXT, existing progress and handover plus team model/amendment/evaluator sources without switching branches. Earlier code, tests and Phase 1 evidence were preserved. No staging, commits, pushes, PRs or merges.
- Added `typedflow/experiments/{conditions,model_io,moiz}.py`: explicit g2/g3/abl/g2x settings and model/source-versioned condition/run IDs; shared initial generation per comparable system/task/repetition; separate B0 DAG path; static-validation and history ablations with runtime/repair safety retained. Initial and recovery prompts receive only objective/inputs/tool permissions/output schema, never expected answers or solver fields. Repetitions remain independently keyed.
- Joins generation and recovery calls, original logical tokens versus fresh-inference tokens, per-call latency/cache/error metadata, full prompt hashes/messages, workflow versions/diffs, timed trace copies, recovery decisions, realised/rejected faults, conditional recoverability and oracle outcomes. Optional runtime trace observation keeps real timestamps out of model history so offline repair prompts remain reproducible. Unknown usage/provider errors/unsupported faults explicitly invalidate evidence and block pilot reporting without silently discarding rows.
- Added a dev-only frontend and isolated source assembler. Selected exact product/shared-builder/oracle/metrics/stats/tables/model-profile files are read from the local team ref into fresh scratch alongside current Moiz code, with individual file/source/Sherpa hashes. No competing canonical `eval.run` or matched-attempt Gap 1 runner was created. Those team-owned interfaces and reviewed branch integration remain pending; they are absent from the available local ref. Stub and live caches are kept separate by explicit evidence/profile/fixture provenance.
- **18 focused Phase 6 tests passed; 338 root tests passed; 4 archived baseline unittest tests passed.** Focused checks exercise real Sherpa with stub providers, plan sharing and seed isolation, no oracle leakage, static/history ablations, actual drift patch/version/token joins, provider/missing-usage/schema failures, unsupported-target reporting rejection, record-tamper guards, dev-only/fresh-output guards, end-to-end three-domain primary/secondary pilot CLI, offline replay and unchanged team reporting/statistics. One-repetition McNemar significance is correctly rejected.
- Saved evidence at `results/phase6_stubbed_dev_20261105/`: **g2 30 rows / 7 oracle failures; g3 15 / 5; abl 6 / 2; g2x 30 / 7; zero invalid rows**. All zero-fault runs passed. These 81 dev rows use manual-fixture responses, synthetic token counts and explicit repair abstention, not real model quality. Another 81 rows under `replay/` are offline duplicates, not additional samples. The saved-evidence verifier confirms identical run/condition/initial-plan IDs, versions, outcomes, stores, realised/rejected faults and logical token totals, with all replay calls cached and zero new-inference tokens. g2/g2x fault schedules pair exactly. JSON/CSV reports were produced by unmodified team utilities.
- Stub loop times were g2 1.931 s, g3 .831 s, abl .396 s and g2x 1.745 s, excluding startup. **No live full-grid wall-time estimate is justified** by stub/cache timings; manifests record it as null. The Phase 6 dev run-record/reporting exit check is demonstrated with the real runtime and stubbed model transport. Full experiment completion is not claimed.

```powershell
$env:PYTEST_DISABLE_PLUGIN_AUTOLOAD = '1'
$env:PYTHONDONTWRITEBYTECODE = '1'
tmp/python313/python.exe -m pytest -q tests/test_experiment_conditions.py tests/test_experiment_runtime.py tests/test_experiment_pilot.py --basetemp tmp/phase6-focused-final # 18 passed
tmp/python313/python.exe -m pytest -q --basetemp tmp/phase6-suite-final # 338 passed
Push-Location typedflow-baseline
python -m unittest discover -s tests -v # 4 passed
Pop-Location
tmp/python313/python.exe results/phase6_stubbed_dev_20261105/verify.py # all four saved pilots/replays verified
```

Used the existing scratch Python 3.13.12/dependencies and actual pinned Sherpa source. Tests ran outside the sandbox for the existing Windows asyncio internal socket pair. Only the unused upstream NLTK import-time downloader was suppressed, not engine classes. No models were installed/downloaded, no live inference was attempted and no paid APIs were called.

**Pending before freeze:** approved team branch integration/run schema/shared orchestration; agreed fault-policy and cap-zero semantics; resolve the G3 reuse mismatch. G2 E3 cap 10 has 60 tools/40,000 recovery tokens, while G3 TF cap 10 has 20/4,000. Their records cannot be pooled as one condition. G3 cap 2 can reuse equivalent G2 TF, but cap 10 needs its own runs unless the plan is changed by the owner. With 60 test tasks and three reps this means 720 additional G3 rows for caps 0/1/4/10, rather than 540 from also reusing E3. No full grid was launched.

**Pending live testing:** pinned Ollama/model digest/version and JSON/text smoke checks for both profiles; prompt/context ceilings (especially secondary 4,096 context), actual usage/latency, model generation/patch/replan quality and live dev replay/pairing; hardware-based wall-time estimate. Exact smoke and dev pilot commands, fresh paths and the shared-runner boundary are in `docs/EXPERIMENT_INTEGRATION.md`. Full g2/g3/abl/g2x runs require separately authorized frozen code/data/prompts/budgets/models/seeds and all repetitions. Existing upstream import-time NLTK and conservative write-replay limitations remain. Phase 7 was not started.

### Phase 7 — supervised CLI, inspector and offline demo

- Started from clean `dev-moiz` at `18eb8baf44cc5e458ec6ed4275c25355b7acd8fe` (Phase 6 committed by the user before this session). Read the handoff, CONTEXT 9.7, existing progress and handover. Preserved earlier evidence and team-owned code. No staging, commits, pushes, branch changes, merges or PRs.
- Extended the existing CLI with `run` and `inspect`. Runs accept task JSON or explicit objective/inputs/tool capabilities/output schema, optionally a provided spec, model profile, cache, fault rate/repetition, recovery mode, supervision and a fresh recording path. Output includes validation reports, Mermaid source for every workflow version, structural diffs, live trace events, usage and final outcome; `--show` adds full specs. The existing `validate` command remains compatible. Model requests default to offline cache-only; `--allow-live` explicitly enables local Ollama. Interactive requests use a separate cache namespace from experiment/stub entries. Task oracle/solution fields are excluded from prompts and saved interactive task data.
- Added the injectable approval gate after live/static validation, replay safety, native compilation and run-wide limit checks, immediately before changing the active machine/belief. Shows the validated candidate, diff and resume information. Only literal callback `True` approves. Console `y`/`yes` approves; rejection, EOF, interruption or callback error abstains without installing the candidate or executing later tools. Changed fallback and replanning are also gated; same-spec deterministic retry is not. This does not approve every initial tool call or roll back earlier side effects. Default experiment controllers remain non-interactive.
- Added offline record normalization/loading/selection for current JSON/JSONL and earlier wrapped runtime evidence. The optional `app/inspector.py` shows versions side by side, local Graphviz previews with Mermaid source, validation/diffs/full specs, trace/failures, recovery decisions/approvals, usage/outcome and provenance. It does not execute loaded recordings or contact providers. Missing optional data is labeled; malformed records and missing files produce errors. Streamlit is an optional `[inspector]` dependency, not a mandatory runtime dependency.
- Saved `results/phase7_demo/{approved,rejected}.json`, safe task JSON and manifest. The actual pinned Sherpa engine and real hash schedule reproduce persistent order-list drift (seed 4015, dev task `crm_order_count_01`, repetition 28, rate .25). A clearly labeled scripted provider supplies the manual plan and downstream reference patch. Scripted approval installs version 1 and returns `{"count": 4}`; scripted rejection keeps version 0, stops after two tool attempts and abstains with null output. Both preserve the proposed patch, validation, decisions, synthetic usage and trace. The selected demonstration repetition is not experimental sampling; the reference comparison is not the team oracle. Package and actual Sherpa source hashes are retained.
- **36 focused core Phase 7 tests passed; 374 root tests passed with one optional Streamlit module skipped in the ordinary environment; 2 actual Streamlit AppTest checks passed separately; 4 archived baseline unittest tests passed.** Covers approval/rejection/error/mutation isolation, invalid/uncompiled proposals never prompting, replan/fallback gating and retry exemption, unchanged non-interactive execution, CLI objective and provided-spec paths, no oracle leakage, real OllamaAdapter with stub transport/scoped SQLite/offline replay and misses, malformed/missing/partial records, Phase 6 record loading, fresh output guards and the documented offline demo. The actual optional Streamlit tests cover side-by-side diagrams/Mermaid source, multi-run selection, usage and missing/malformed/partial data. Desktop browser verification also showed the saved successful outcome, two rendered workflow graphs, source, validation and diffs correctly. The temporary local server was stopped afterward.

```powershell
$env:PYTEST_DISABLE_PLUGIN_AUTOLOAD = '1'
$env:PYTHONDONTWRITEBYTECODE = '1'
tmp/python313/python.exe -m pytest -q tests/test_inspection.py tests/test_supervised_runtime.py --basetemp tmp/phase7-focused-final # 36 passed
tmp/python313/python.exe -m pytest -q --basetemp tmp/phase7-suite-final # 374 passed, 1 optional module skipped
# With the optional extra installed: python -m pytest -q tests/test_inspector_streamlit.py
# This session used isolated scratch UI dependencies:
tmp/python313/python.exe -c "import sys; sys.path.insert(0, 'tmp/phase7-ui-deps'); import pytest; raise SystemExit(pytest.main(['-q','tests/test_inspector_streamlit.py','--basetemp','tmp/phase7-streamlit-tests-final']))" # 2 passed
Push-Location typedflow-baseline
python -m unittest discover -s tests -v # 4 passed
Pop-Location
tmp/python313/python.exe -m typedflow.cli inspect results/phase7_demo/approved.json --show
tmp/python313/python.exe -m typedflow.cli inspect results/phase7_demo/rejected.json --show
```

The full suite and actual Streamlit headless checks ran outside the sandbox because their Windows asyncio internal socket pairs hang inside it. Streamlit 1.66.1 and its dependencies were installed only in ignored `tmp/phase7-ui-deps`; the existing runtime environment and pinned timezone data were not changed. UI dependency paths were used only by the isolated UI checks/server, not the workflow suite. The CLI/demo narrowly suppress the unused upstream Sherpa citation NLTK downloader; no engine classes are mocked. No models were installed/downloaded, no live inference was attempted and no paid APIs were called. `.gitignore` was reviewed: all new environment/test scratch remains under already-ignored `tmp/`; reviewable demo evidence stays visible. No ignore changes were needed.

**Pending testing:** both pinned local models' JSON/text compatibility, prompt/context fit, real generation/repair/replan behavior, usage/latency, supervised live drift acceptance/rejection and interactive-cache replay. Browser file-upload interaction and responsive/cross-browser layout checks remain manual follow-ups; desktop rendering and headless path selection were verified here. Exact offline demo, console approval, inspector installation and future live commands are in `docs/SUPERVISED_DEMO.md`. The Phase 7 exit check is demonstrated with real Sherpa and scripted model/approval inputs, not live model evidence. Phase 6's reviewed team integration/shared runner, budget/fault-policy agreement, freeze and full experiment authorization remain pending; this phase does not complete those experiments. Existing conservative write replay and upstream NLTK limitations remain.

### Basit — Windows setup, Sherpa S1 fix, tooling and live dev pilots (2026-11-06)

- Moved the project to a Windows laptop (RTX 3070 Laptop 8 GB, 15.2 GB RAM). Followed `SHIFT_TO_WINDOWS.md`: Python 3.12 venv via `uv`, Sherpa fork cloned next to the repo, Ollama 0.40.4 with models on D:. Both models installed; full digests match `configs/models.yaml`.
- **Tests:** 592 pass, none skipped (479 before this session). A first run failed one test only because Windows git converted `configs/models.yaml` to CRLF; fixed with `*.yaml text eol=lf` in `.gitattributes`.
- **Sherpa fork (`basitkhvn/sherpa`, `dev-basit`, `679f4fa`):** NLTK punkt is downloaded lazily instead of at import (S1). TypedFlow pin bumped. Regression tests added on the Sherpa side.
- **New tooling and tests in this repo:** `typedflow/experiments/prompt_budget.py` (L4 prompt size vs context), `typedflow/eval/audit.py` (I3 record-contract audit), CI workflow `.github/workflows/tests.yml` (R1, not yet run on GitHub), inspector upload tests (U1), write-replay audit pins (S2), ordinary-checkout three-domain oracle regression (I1/I5).
- **Live dev pilots** (`results/pilot/README.md`): smoke tests on both models, then one dev task per domain, one repetition, for g1 (both models), g2, g3, abl and g2x. All complete, all audit clean, peak GPU 76 C under a temperature guard (start <= 68 C, kill at 82 C). Offline replay reproduced all 21 g1 outcomes with zero fresh inference; a cache miss failed explicitly.
- **Findings for the team:** (1) first-attempt `tfsm` plans fail static validation on both models (mainly V001), so in g2/g3/g2x no plan executed and faults/recovery were never exercised; only `tfdag` with validation passed the oracle (2 of 3). This is a floor effect, not the >80% ceiling. (2) 8B 4,096 context: no overflow in the pilots (largest prompt 3,230 tokens) but thin headroom. (3) mean fresh call 13-15 s including reload. Decisions on prompts/format and the 8B context are the team's; nothing pinned was changed.
- A full 5-task dev run (105 rows) was stopped after 27 rows by system memory pressure and not restarted; it is not part of the evidence.
- No push to `main`, no tag, no merge, no freeze. Commits are small and on `dev-basit`.


### Basit - held-out R-L baseline and repetition 1 (2026-11-08)

- Set up a separate checkout at `v1-freeze` (`839b8ca`) and restored the frozen product test file byte-for-byte from `raw-snapshots.zip`. All runs used the guard (`tools/gpu_guard.py`), canonical Qwen3.5 4B, no paid API, no tuning.
- **A, R-L on the 15 held-out tasks, rep 0** (`results/heldout_rl_20261108`, 30 rows): 4/15 at rate 0, 2/15 at .25; 3 retained provider/format/safety failures; exact replay with 0 fresh calls.
- **B, repetition 1, seed 4016** (`results/heldout_rep1_20261108`): g1 105, g2 150, ablation 30, g3 75 plus 60 manual controls; audits 0 errors; exact replay with 0 new inference tokens. Full TF 1/15 at each rate (was 0/15): `scheduling_local_time_02` passed validation, met an injected fault at .25, recovered by one deterministic retry (no model call) and succeeded; the same task is the only pass at every g3 cap. Best generation arm G1-B-dag 5/15 (was 6/15); manual M0 3/15 and M1 8/15 at .25 (was 3 and 5). Outcomes differ from rep 0 on 85/105 g1 and 143/150 g2 comparisons.
- **Repetition 2 (seed 4017)** (`results/heldout_rep2_20261108`): same design; audits 0 errors; exact replay 0 new inference tokens. G1-B-dag 5/15, full TF 1/15 at each rate (the same task; at .25 no fault hit it), every cap 1/15, ablation 2 and 1, manual M0 15 and 2, M1 15 and 10 (rate 0 and .25). Only one faulted observation recovered (no-validator ablation, `product_currency_quote_02`, retry); no model patch ever succeeded.
- **R-L, reps 0-2** (`results/heldout_rl_reps_20261108`, 90 rows): 4/15 and 2/15 in every repetition; re-run of rep 0 reproduced all 30 original outcomes; exact replay with 0 fresh calls.
- The paper source and README now describe three repetitions plus R-L; the PDF still needs a rebuild (no LaTeX here). - **Qwen3 8B held-out, rep 0** (`results/heldout_8b_20261108`): (8192-context trial profile, 255 rows, audit 0 errors, exact replay): validated DAG 8/15, unvalidated DAG 5/15, state-machine variants 0-2/15, and full TF, E0-E3 and B0 0/15 at both fault rates with no realized scheduled fault.
- **Qwen3 8B reps 1 and 2** (seeds 4016, 4017; `results/heldout_8b_rep{1,2}_20261108`): every one of the 255 outcomes per repetition equals repetition 0 (temperature 0 makes the 8B deterministic); audits 0 errors, exact replay 0 new tokens.
- **Qwen3 8B ablation, caps, manual (all three reps)**: full TF 0/15 at every cap; no-validator 1, 0, 0 of 15 and no-history 0 (their plans reach execution and meet 4, 3, 4 faults, recovery decisions made, none passed); manual controls equal the 4B ones (model-independent). Audits 0 errors, exact replay.
- **Other 45 test tasks, rep 0, both models** (`results/heldout_rest45_{4b,8b}_20261108`): over all 60 tasks, validated DAG 20/60 (4B) and 27/60 (8B), full TF 4/60 and 0/60, caps 4/60 and 0/60, no-validator 6 and 7. Audits 0 errors, exact replay. Paper has a new 60-task table; all stats in `results/final_stats_20261108`.
- Open: LangGraph on the 45 tasks, more repetitions of the 45, Turnitin, `phase2-final` release.

### Basit - dev-only prompt and hint changes, handoff to Raahim (2026-11-06, evening)

- **Why:** the first live pilots showed every first-attempt `tfsm` plan failing static validation, mostly V001 (schema), so faults and recovery were never exercised. A real example: for `crm_order_count_01` the model's `tfdag` plan had the right steps but pointed `output` at `n3.count` (an integer) when the task wants an object; the generic retry hint did not tell it how to fix that.
- **Changes (dev-informed, wording only; the validator accepts and rejects exactly the same plans):** `typedflow/validator/hints.py` (new) gives specific retry hints for guard values (`{"const": ...}`), argument wrapping, `action: null`, and output shape, naming the step whose result already fits; `generate_tfsm.md`/`generate_tfdag.md` state the output and no-null-action rules; the toy `tfsm` example now includes an action-less transition. Tests: `tests/test_validator_hints.py` (8). Commits 438998c, 4cc7c03, 7c2d718. Full suite: 600+ passed.
- **Live check (4B, g1, one dev task per domain, one rep; `results/pilot/g1-qwen35-hints`, `-hints3`, `-hints4`; audit clean):** `tfdag` with validation 2/3 -> 3/3 oracle passes; `tfsm` with validation 0/3 -> 1/3; all V001 errors gone. Remaining errors are plan-logic ones (dead-end states, unguarded transitions shadowing others, values not set on every path). 3 tasks on one model is an early sign, not a finding. A fourth run (`hints2`) was stopped by the temperature guard at 82 C and is not committed.
- **Handoff:** next steps are assigned to Raahim in `docs/HANDOFF_RAAHIM.md`. `tools/gpu_guard.py` (temperature guard used for all live runs) is now in the repo.
- **Branches:** with Basit's explicit permission, `dev-basit` was fast-forwarded into `main` so Raahim can pull. No tag, no freeze, no test-split run. Sherpa fork `dev-basit` is unchanged since `679f4fa`.

- **X1 exploratory recovery on executable plans** (`results/x1_exec_recovery_{4b,8b}_20261108`, `results/x1_summary_20261108`): E0 recovers 0 faulted runs; E1 fixed retry/fallback 10 of 30 and 13 of 47 (4B), 16 of 43 and 11 of 68 (8B); E3 and TF add 3-4 cells for 4B, none for 8B. Exact replay for 8B; 694 of 700 for 4B (six length-ended calls are not cached).

**ASSIGNED TO RAAHIM (2026-11-08):** all remaining work (verify paper numbers, build the PDF at 8-10 pages, Turnitin and AI reports on the final PDF, `phase2-final` tag, submission by 11:55 PM Sunday 8 Nov) is listed in order in `docs/HANDOFF_RAAHIM_20261108.md`. Experiments are finished.
