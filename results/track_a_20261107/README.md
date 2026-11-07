# WorfBench Track A: implemented pipeline and live pilot

Date: 7 November 2026. This package demonstrates the real text-mode model adapter,
paired S0/S1 generation, structural checks, official CPU node/graph scoring and
exact offline replay. It is **not the complete 200-task, three-repetition grid**.

**Later authorization:** the user approved the full 2,400-row grid with the
tested 8,192-context secondary profile. It is running in the separate
`results/track_a_full_20261107` directory. This pilot package remains unchanged
as independent integration evidence; full results are not claimed until checked.

## Scope and actual results

Twelve fixed tasks (the first three per family in the frozen manifest order),
S0/S1, one repetition, both installed models: **48 live observations**. There
were zero provider-invalid observations. Every model's S0/S1 first request is
shared; S1 receives at most one structural-feedback regeneration. No reference
workflow is sent to generation. No prompt or validation tuning followed results.

| Profile | S0 structurally valid | S1 structurally valid | S0 node F1 | S1 node F1 | S0 graph F1 | S1 graph F1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Qwen3.5 4B, context 8192 | 9/12 | 10/12 | 0.704451 | 0.727600 | 0.525056 | 0.566723 |
| Qwen3 8B, context 8192 dev trial | 7/12 | 9/12 | 0.687761 | 0.729427 | 0.479798 | 0.521465 |

Structural validity is not semantic correctness. Metrics are the official CLI's
node/graph F1 labels, not a reimplementation or executable-workflow success.
No significance or full-benchmark superiority is established by one repetition
on these selected tasks. Per-family structural counts and actual usage are in
the model summaries; optional official per-family scoring is implemented via
`track_a_score --by-family` but was not run for this pilot.

## Immutable inputs and scoring

- Frozen input: `typedflow-baseline/data/worfbench/evaluation_tasks.jsonl`, original
  SHA-256 `e2aff289ffd020382583d3ac0203a2e4de1d9c298528d3069bc081c708e64907`.
  The Phase 1 archive is read only and unchanged.
- Official upstream: `zjunlp/WorfBench` commit
  `38a6455557128dffceae9a08ffd745f04a4a9d03`, verified clean before prompt/scoring use.
- Official two-shot prompt construction and `node_eval.py` are unchanged. The
  Windows wrapper passes forward-slash paths to accommodate upstream path parsing.
- Matching model: `sentence-transformers/all-mpnet-base-v2`, revision
  `e8c3b32edf5434bc2275fc9bab85f82640a19130`, threshold **0.6**. The downloaded
  snapshot and file checksums are recorded in `matching-model.json`.
- CPU-only environment on D:, actual dependency versions in
  `scorer-environment.txt`; model cache remains on D:. No scoring GPU use or
  shared project-environment dependency changes. No paid API calls or DeepSeek
  balance spent. The 619 MB CPU wheel cache was moved to D: after hash verification.
- Canonical `configs/models.yaml` unchanged. Both use temperature 0, thinking
  disabled, output allowance 1500, text-mode override and independent seed
  `4015 + rep`. Secondary uses the already labelled 8192-context dev profile;
  it does not promote that setting over canonical 4096.

## Evidence inventory

- `qwen35-pilot`, `qwen3-8192-pilot`: complete source identities, task selection,
  model profiles, flushed JSONL, prompts, successful responses and call usage.
- Dedicated `*.sqlite` caches: successful responses only, separated from the
  executable-track experiments by cache file and `track-a-v1` request scope.
- `qwen35-official-portable`, `qwen3-8192-official`: aligned gold/pred arrays,
  official node/graph scores, input hashes and model provenance. No tasks omitted.
- `qwen35-official`: initial failed Windows invocation, preserved with explicit
  errors, no fabricated scores. The portable wrapper fixes only CLI path strings.
- `qwen35-replay`, `qwen3-8192-replay`: same 48 outcomes and logical usage, all
  cached and **zero fresh LLM inference**. These are duplicates, not extra samples.
- `*-audit-replay.json`: all expected rows, zero contract errors, exact replay.
- `*-summary.json`: per-system/family structural counts, actual usage and timings.
- Guard/scorer/test logs and raw source/evidence snapshots accompany the package.

Hardware limits: 58 C start / 86 C stop / 2 GiB available RAM. Guard peaks:
4B **67.94 C**, 8B **71.41 C**. Models ran sequentially and unloaded afterward;
official scoring ran on CPU between generation jobs. No guard stop occurred.

## Remaining full-run decisions and estimate

The original grid is 200 tasks × 2 systems × 2 models × 3 reps = **2,400 rows**.
This pilot accounts for neither that coverage nor three independent repetitions.

Measured fresh requests: 15 for 4B (109.82 seconds total, mean 7.32 s), 17 for
8B (176.59 seconds total, mean 10.39 s), including loading. Scaling each pilot
by 50 gives roughly **4.0 hours of model API time** for the full two-model grid.
This is a qualified scenario: full-set prompt lengths, regeneration rates,
cooling, memory pressure and official CPU scoring can increase wall time.

`full-prompt-budget-estimates.json` examines all 200 official prompts without
inference. Its conservative character-based estimate flags 50 function-calling
tasks for the canonical 4096-context secondary profile; at 8192 context one task
(`toolbench_107`, 20,418 characters) still exceeds estimated room after the output
reserve. These are estimates, not measured overflow events. S1 needs additional
feedback/response headroom. No inputs are truncated or silently removed.

Before the full grid, agree the final secondary context/output policy and any
scope amendment, then use the reviewed source/profile with fresh directories.
No full run, project freeze tag, main merge or new benchmark claim is made here.

## Integration with Moiz's work

Implementation touches only new `track_a*` modules/tools/tests, the independent
scorer requirements file, `docs/TRACK_A.md` and this evidence directory. It does
not edit the executable runner, model adapters, repair/runtime, UI, `pyproject.toml`
or shared progress/pending files. The existing adapter API is consumed unchanged.

Commands and setup are in `docs/TRACK_A.md`. Full offline regression:
**629 passed, no skips**. Keep this implementation/pilot completion distinct
from the remaining full evaluation.
