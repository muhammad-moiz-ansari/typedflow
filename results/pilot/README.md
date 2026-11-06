# Live dev pilots on the Windows laptop (2026-11-06)

**Status: live-verified small dev pilots. These are NOT experiments.** One dev task per
domain (CRM, product, scheduling), one repetition, split `dev`, run with `--allow-live`
and `--allow-dirty` before any freeze. Nothing here is test-split data, nothing was tuned,
and no result should be quoted as a finding about TypedFlow. They validate that the
models, runtime, runner and records work, and they expose the problems listed below.

Environment: Windows 11 Pro, AMD Ryzen 7 6800H, 15.2 GB RAM, NVIDIA RTX 3070 Laptop GPU
(8 GB), Ollama 0.40.4, Python 3.12.16, pinned Sherpa fork `679f4fa`, models stored on D:.
Both model digests equal `configs/models.yaml` (`qwen3.5:4b` d8b0f5e9…, `qwen3:8b` 500a1f06…).
Every live run ran under a GPU temperature guard (start <= 68 C, kill at 82 C, models
unloaded afterwards). Peak temperature across all runs: 76 C.

| Folder | Command (all with `--split dev --limit-tasks 1 --reps 1`) | Rows | Status |
| --- | --- | --- | --- |
| `g1-qwen35` | `--exp g1` (primary, 4B) | 21 | complete |
| `g1-qwen3` | `--exp g1 --model qwen3` (secondary, 8B) | 21 | complete |
| `g2-qwen35` | `--exp g2` (rates 0 and .25) | 30 | complete |
| `g3-qwen35` | `--exp g3` | 15 | complete |
| `abl-qwen35` | `--exp abl` | 6 | complete |
| `g2x-qwen3` | `--exp g2x` (secondary, 8B) | 30 | complete |
| `g1-qwen35-replay` | the `g1-qwen35` command without `--allow-live`, same cache | 21 | offline replay |
| `g1-qwen35-miss` | same with `--reps 2`: rep 1 was never run, so every rep-1 call is a cache miss | 42 | `reporting_blocked` on purpose |

Each folder has `runs.jsonl`, `manifest.json` and `tables/`; each live run has its own SQLite
cache next to it (`*.sqlite`). `python -m typedflow.eval.audit <runs.jsonl>` reports 0 errors and
0 warnings on every complete live folder.

| `g1-qwen35-hints`, `-hints3`, `-hints4` | `--exp g1` after dev-only prompt/hint changes (same flags) | 21 each | complete; `hints4` is the latest prompts |

The three `hints` rows are **dev-informed changes** (see `PROGRESS.md`): `tfdag` with validation 3/3 oracle passes, `tfsm` with validation 1/3 (was 0/3), no V001 errors left. The g2/g3/abl/g2x rows above used the earlier prompts. `g1-qwen35-hints2` was stopped by the temperature guard and is not included.

A ninth run, `g1-qwen35-dev5` (all five dev tasks per domain, 105 planned rows), was **stopped
after 27 rows** because the machine ran low on memory and Claude Code ended the background job.
It is incomplete, is not included here and was not restarted. Its extra cache entries are in
`qwen35.sqlite`.

## What the pilots show

1. **Generation is the bottleneck, not recovery.** In `g2`, `g3` and `g2x` every TF/E0/E1/E3 run
   ended `invalid_plan`: the first plan and its one guided regeneration both failed static
   validation, so nothing executed. Realised faults and recovery decisions are 0 in all of
   them. The fault, repair and budget machinery was therefore **not exercised live**; its
   behaviour with real models is still unknown. Only B0 (no validation) executes, and it fails
   the oracle.
2. **Dominant validation failure: V001 (schema).** For `G1-A` first attempts the errors are
   guard objects that do not match the schema, `output_key` in the wrong place, and missing
   terminal transitions (V022/V031). The `tfdag` representation with validation (`G1-B-dag`)
   was the only arm that passed the oracle (2 of 3 tasks, on both models).
3. **Dev ceiling check (D1): not triggered.** The rule is ">80% of G1-A plans executable means
   harden the tasks". Executable G1-A plans: 0/3 on each model. The tasks are not too easy; the
   problem is the opposite floor effect. Three tasks is a small sample: the partial 27-row
   dev-set run agreed (0/4 contract-valid, all V001).
4. **`TF-no-validator` does execute** (3/3 plans run, 3 recovery decisions, no oracle pass), so
   the static validator is what blocks execution of the model's plans.
5. **Context (L4).** No overflow occurred on the 8B model's 4,096 context: the largest prompt was
   3,230 tokens. Headroom is thin for second-attempt prompts (about 3.2k in plus up to 1.5k
   output). Measured 3.43 characters per token. A prompt-size estimate that reserves the whole
   1,500-token output cap says 11/15 dev `tfsm` and 6/15 `tfdag` first-attempt prompts would
   not fit (`python -m typedflow.experiments.prompt_budget`); that is pessimistic because real
   outputs were 170-1,000 tokens, but it shows the margin is small. Larger tasks could overflow.
6. **Replay (L7, generation only).** Replaying `g1-qwen35` from its cache with no model access
   reproduced all 21 outcomes, spec versions and generation statuses exactly, with 0 fresh calls
   and 0 fresh inference tokens; the original logical token usage (71,509 input) was preserved.
   Run ids differ from the live run on purpose (they include the code version). A cache miss
   fails explicitly (`No cached Ollama response for qwen3.5:4b generate rep=1 …`), the 21 affected
   rows are kept as `experiment_valid: false` and reporting is blocked. Repair/replan replay is
   not covered because no repair ran.

## Timing (partial input for D2, not an estimate)

Mean fresh model call: 13.4 s (4B), 15.1 s (8B), max 19 s. Each call includes a model reload
because the adapter sends `keep_alive: 0`. Fresh calls per row were 0.3-1.2 because plans are
shared across systems and repetitions. Recovery calls were never made, so a full-grid estimate
cannot be derived from these runs. As a scale only: each fresh call costs about 14 s, so 6,480
rows at one call each would be roughly 25 hours, and every extra call per row adds the same again.
