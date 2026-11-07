# Completed reduced held-out evaluation — 7 November 2026

**420 observations; one repetition, canonical Qwen3.5 4B.** The group head explicitly requested a much shorter Qwen-only evaluation and cancelled DeepSeek before any paid inference. Generation is finished. All 420 observations replay with unchanged outcomes/versions/logical usage and zero fresh inference. The 360 generated records have zero contract-audit errors; 40 experiment-invalid observations remain retained and formal reporting is blocked. These are counts over attempts, not independent error incidents, because compatible generation calls are shared.

| Grid | Rows | Evidence |
| --- | ---: | --- |
| g1 | 105 | All 15 selected tasks x seven conditions |
| g2 | 150 | Same tasks x five systems x rates 0/.25 |
| abl | 30 | Same tasks x two component removals |
| g3 | 75 | Same tasks x five budget caps |
| manual controls | 60 | M0/M1 x both rates |

## Findings

- Held-out generation correct /15: B0 0, G1-A 2, G1-A-dag 4, G1-B-dag 6, E0 0, G1-U2 0, G1-V2 1. Provider-invalid counts are 0,3,0,0,2,2,2 respectively.
- All five g2 systems have 0/15 oracle success at both rates. No scheduled fault is realised in those grids, so they do not measure effective recovery.
- The no-validator ablation solves 1/15; no-history solves 0/15. The former reaches two faulted observations and five recovery decisions, but does not establish valid successful live patching.
- Every g3 cap (0,1,2,4,10) solves 0/15. A success-cost frontier cannot be established from this generation floor.
- Manual controls solve 15/15 at zero faults. At .25, M0 solves 3/15 and fixed-recovery M1 solves 5/15. These establish authored-plan runtime controls, not learned repair effectiveness.

The system's current local full-TF configuration is inadequate on this held-out sample. Do not tune prompts on these outcomes or claim the larger dev pilot counts are held-out results. Negative findings remain valid evidence; the research hypotheses are not confirmed.

## Scope and provenance

The selected 15 IDs were fixed before inference, one lexicographically first held-out ID per domain/template. No task was selected or omitted for its outcome. Code/model/task settings remain at original v1-freeze commit 839b8ca. The three-repeat run stopped with 145 observations (105 complete rep0 plus 40 partial rep1); both original directories remain preserved. The 450-row continuation reused all 105 rep0 rows unchanged and finished g2/abl/g3. The last reduction omitted held-out R-L model generation and finished 60 manual controls on CPU. Any interrupted R-L rows remain outside this result set.

The final scope omits the other 45 test tasks, additional repetitions, held-out R-L and executable secondary-model replication. WorfBench remains a separate single-repeat, two-model result. One Qwen repetition cannot provide between-repeat SD or meet the original three-repeat requirement. DeepSeek was not used; the key is never included here.

`identity.json`, `summary.json`/CSV and `audit.json` describe the final result. `verified-replay/` contains the successful zero-inference reconstructions; `base-replay-comparison.json` verifies all sixty controls. Replay duplicates are not new samples. `replay/g1` preserves an initial 35-row reconstruction that stopped on a prompt mismatch: rebuilding semantically equal product tasks changed JSON field order. The verified helper reads the exact recorded task JSON objects/order instead; no live plans or prompts were changed.

## Reproduction

Use the original frozen checkout and installed pinned Sherpa/model profile. Restore exact physical files from raw snapshots when necessary; the frozen product input is CRLF despite normalized Git JSONL storage. To replay a generated grid from the repository root, use a fresh destination:

```powershell
.venv/Scripts/python.exe results/heldout420_20261107/replay_heldout_records.py --source results/heldout420_20261107/g1 --cache results/heldout420_20261107/tf.sqlite --out-dir tmp/my-heldout-replay-g1
```

Repeat for g2/abl/g3. The helper uses the original predeclared plan/task bytes from results/heldout_reduced_20261107 and preserves provider errors; cache misses fail without inference. Manual controls use base_run.grid with the same selected task objects, one repetition, rates 0/.25 and systems M0/M1. Do not run the default all-system base CLI and mistake a new R-L run for this reduced scope.

No paid inference or additional GPU work is needed for these checks. Paper/README updates, final review, real Turnitin reports and final submission release remain separate completion items.
