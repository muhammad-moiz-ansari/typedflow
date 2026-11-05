# Moiz's Phase 6 experiment integration

`typedflow.experiments.moiz.MoizSystems` is the executable system adapter for the
team evaluator. It is not a replacement for the team-owned shared runner or Gap 1
matched-attempt controls. `run_condition(task, condition, rep)` returns one
oracle-checked, reporting-compatible record. Inject the provider, pinned model
profile, catalog, oracle and source provenance explicitly.

The adapter supports B0 (existing typed DAG prompt, no recovery), E0 (validated
TFSM, no recovery), E1 (fixed retry/fallback), E3 (large-budget model recovery),
TF, TF-no-validator and TF-no-history. The last two disable initial static
validation and failure history respectively; runtime schema enforcement and
repair safety checks remain enabled. E0/E1/E3/TF share the same validated initial
generation pipeline per task, repetition, model and contracts. B0 uses its own
representation. The static-validation ablation shares the first model response
but skips validation-guided regeneration. Oracle fields never enter prompts.

Condition identities include the full profile, representation, budgets, fault
schedule version, ablation/generation policies, evidence kind and actual source
provenance. Run identities additionally include the task hash and repetition.
Initial plans and response memoization keep repetitions independent. Spec versions,
diffs, prompt messages/hashes, recovery decisions, realized/rejected faults and
oracle outcomes are retained. Timed trace copies are observed separately, so
timestamps do not change model-visible recovery prompts or break cache replay.

Cost joins initial generation and runtime recovery. Logical token counts include
cached calls; fresh-inference token counts exclude cache hits and shared plans.
Per-call provider latency and cache status are retained; total wall time measures
this invocation. Unknown usage is flagged, never presented as measured zero.
Unsupported fault targets, provider errors and missing usage invalidate a run and
block pilot reporting without silently dropping it. An unsuccessful oracle result
is a recorded experimental outcome, not itself an invalid run.

## Grids and a pre-freeze budget issue

- `g2`: B0/E0/E1/E3/TF at fault rates 0 and .25, primary Qwen3.5 4B.
- `g2x`: the same conditions with secondary Qwen3 8B, sequentially.
- `g3`: TF recovery-call caps 0/1/2/4/10 at .25, all with 20 tool attempts and
  4,000 recovery tokens.
- `abl`: both TF ablations at .25 with normal TF budgets.

E3 uses 10 calls / 60 tools / 40,000 recovery tokens. Therefore E3 cap 10 is
**not** interchangeable with G3 TF cap 10 (10 / 20 / 4,000). A reuse signature
matches G2 TF to G3 cap 2, but refuses this E3 reuse. With 60 test tasks and three
repetitions, the four additional G3 caps require 720 rows, rather than the 540
additional rows that reusing E3 would imply. The owner must resolve that plan
before freeze. Cap zero currently permits deterministic retry/fallback but no
recovery LLM call. Fault-policy and cap-zero agreement remain pending as recorded
in earlier phases.

## Isolated dev integration and replay

The current branch lacks Raahim's product/shared-builder/evaluator files, and the
local team ref does not contain the canonical `eval.run`/systems harness.
`assemble` reads selected exact sources from local `origin/dev-raahim` and copies
them alongside the current package in a fresh scratch directory. It never switches
branches, fetches, merges or changes the team sources. It records the ref SHA,
individual team file hashes, current package hash and actual pinned Sherpa source
hash. This demonstrates the integration boundary while leaving branch integration
and shared-runner ownership with the team.

Run from the repository root with the supported Python/Sherpa dependencies. The
commands below use the existing local scratch Python. Always choose fresh output
and assembly directories. The pilot accepts dev tasks only and selects the first
declared dev case per domain, repetition 0; it cannot launch a held-out/full grid.

```powershell
$env:PYTHONDONTWRITEBYTECODE = '1'
tmp/python313/python.exe -m typedflow.experiments.assemble --out-dir tmp/phase6-review-assembly
tmp/python313/python.exe tmp/phase6-review-assembly/run_pilot.py --mode stub --models tmp/phase6-review-assembly/configs/models.yaml --model qwen35 --experiments g2 g3 abl --cache tmp/phase6-review-qwen35.sqlite --out-dir tmp/phase6-review-primary
tmp/python313/python.exe tmp/phase6-review-assembly/run_pilot.py --mode offline-stub --models tmp/phase6-review-assembly/configs/models.yaml --model qwen35 --experiments g2 g3 abl --cache tmp/phase6-review-qwen35.sqlite --out-dir tmp/phase6-review-primary-replay
tmp/python313/python.exe tmp/phase6-review-assembly/run_pilot.py --mode stub --models tmp/phase6-review-assembly/configs/models.yaml --model qwen3 --experiments g2x --cache tmp/phase6-review-qwen3.sqlite --out-dir tmp/phase6-review-secondary
```

Stub mode uses the real Ollama adapter and SQLite cache with a manual-fixture
transport. It supplies synthetic usage and abstains on model repair requests;
these are integration checks, not measurements of model quality. Dedicated cache
provenance prevents mixing stub and live evidence. Offline mode forbids provider
access. Reports use the unchanged team oracle/tables; paired statistics are tested,
but the one-repetition pilot cannot support three-repetition McNemar significance.
The unused upstream citation-validator NLTK download is suppressed narrowly during
runtime import in this frontend. No Sherpa engine classes are mocked.

## Pending live checks (do not run until models are available)

First verify both pinned profiles in JSON and text modes:

```powershell
tmp/python313/python.exe -m typedflow.llm.smoke --config tmp/phase6-review-assembly/configs/models.yaml --profile qwen35 --mode json
tmp/python313/python.exe -m typedflow.llm.smoke --config tmp/phase6-review-assembly/configs/models.yaml --profile qwen35 --mode text
tmp/python313/python.exe -m typedflow.llm.smoke --config tmp/phase6-review-assembly/configs/models.yaml --profile qwen3 --mode json
tmp/python313/python.exe -m typedflow.llm.smoke --config tmp/phase6-review-assembly/configs/models.yaml --profile qwen3 --mode text
```

Then, when live dev inference is authorized, run the following **dev pilots**
sequentially with fresh, dedicated live caches and output directories:

```powershell
tmp/python313/python.exe tmp/phase6-review-assembly/run_pilot.py --mode live --allow-live --models tmp/phase6-review-assembly/configs/models.yaml --model qwen35 --experiments g2 g3 abl --cache tmp/phase6-live-qwen35.sqlite --out-dir results/phase6_live_primary_v1
tmp/python313/python.exe tmp/phase6-review-assembly/run_pilot.py --mode offline-live --models tmp/phase6-review-assembly/configs/models.yaml --model qwen35 --experiments g2 g3 abl --cache tmp/phase6-live-qwen35.sqlite --out-dir results/phase6_live_primary_replay_v1
tmp/python313/python.exe tmp/phase6-review-assembly/run_pilot.py --mode live --allow-live --models tmp/phase6-review-assembly/configs/models.yaml --model qwen3 --experiments g2x --cache tmp/phase6-live-qwen3.sqlite --out-dir results/phase6_live_secondary_v1
tmp/python313/python.exe tmp/phase6-review-assembly/run_pilot.py --mode offline-live --models tmp/phase6-review-assembly/configs/models.yaml --model qwen3 --experiments g2x --cache tmp/phase6-live-qwen3.sqlite --out-dir results/phase6_live_secondary_replay_v1
```

Check pinned tag/digest/version, JSON parsing, prompt/context ceilings, generation
and repair/replan quality, actual token usage/latency, zero-fault oracle results,
cross-system pairing and exact offline replay. Measure uncached live pilot timings
on the intended hardware before estimating full-grid duration; stub/cache timings
cannot establish it. Live repair quality also needs the dedicated drift-recovery
acceptance path; the manual stub's abstention does not establish repair quality.

Full frozen experiments remain pending: agreed branch integration and shared run
schema/harness, approved budgets and fault semantics, data/prompt/model/seed freeze,
explicit run authorization, fresh evidence paths and all required repetitions.
There is no truthful full-grid command to give until the team-owned runner/configs
exist at the agreed revision. Phase 7 is outside this change.
