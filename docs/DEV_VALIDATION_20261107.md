# Dev-validation handoff — 7 November 2026

The planned dev batch is recorded. **The current model configuration is not ready for the v1 freeze.** Initial TFSM generation remains weak, provider failures block formal summaries, and live local-patch acceptance did not pass. No held-out inference, freeze tag, paid API call or main merge was performed.

## What changed

- Centralised actionable validator feedback without changing accepted plans, schemas or issue codes. Saved dev plans retain their original decisions/codes.
- Completed two generation revisions. Revision 1 hints retained 1/3 E0 and G1-V2 successes on the small pilot. Revision 2's self-check reduced both to 0/3, so that paragraph was reverted. No further generation tuning followed.
- Added a 2 GiB available-RAM guard, decimal GPU-temperature support and pre-request cooling. The batch used a 58 C launch threshold and the user's subsequent 86 C stop threshold. Three primary-run thermal interruptions were resumed from saved rows/cache. Cooling time is outside API latency and included in run wall time where applicable.
- Fixed a pre-existing plan-pool collision: B0 and G1-A-dag now have distinct template identities. Corrected existing generation-policy labels for DAG prompts and the matched-attempt controls. Tests verify distinct B0/DAG requests and continued reuse within a configuration.
- Added strict offline reconstruction of recorded failures: original error observations retain their token counts/unknowns, without caching them as successful responses. Missing observations fail explicitly.

## Model results

Both profiles used temperature 0, thinking disabled, a 1,500-token output cap and one repetition over all 15 dev tasks. Qwen3 8B used the explicitly separate 8,192-context trial profile; the canonical 4,096 setting and model roles are unchanged.

The table shows **correct answers / attempted tasks**, with provider-invalid observations separately identified. These are descriptive dev counts, not held-out estimates or confirmatory hypothesis tests. Formal tables remain blocked instead of dropping failed observations.

| System | Qwen3.5 4B correct | Provider-invalid | Qwen3 8B, 8192 correct | Provider-invalid |
|---|---:|---:|---:|---:|
| B0 | 0/15 | 0 | 0/15 | 1 |
| G1-A | 3/15 | 3 | 1/15 | 2 |
| G1-A-dag | 4/15 | 0 | 4/15 | 3 |
| G1-B-dag | 5/15 | 0 | 6/15 | 3 |
| E0 | 1/15 | 4 | 1/15 | 2 |
| G1-U2 | 0/15 | 4 | 1/15 | 2 |
| G1-V2 | 1/15 | 4 | 1/15 | 2 |

The original 4B grid is retained, including its pool defect. Its corrected control uses the exact first TypedFlow DAG candidates already observed for G1-B-dag, never the regenerated candidate or oracle-selected output. Verified reconstruction corrected 14 control request identities; all 91 unmodified rows preserve outcomes, versions and logical usage. The 8B corrected-source grid has 105 rows; all 105 replay identically. Both verified replays use zero new-inference tokens.

Each grid has 15 provider-invalid rows. The 4B errors comprise 11 length endings and four token-repeat HTTP 500s; the 8B errors comprise nine length endings and six token-repeat HTTP 500s. Error/usage observations are retained; partial text rejected by the adapter is not available as a successful cached completion.

## Recovery, context and hardware

- Small pilots completed: g2 30 rows, g3 15, abl 6 and g2x 30. Their audits report zero contract errors. Only the ablation pilot realised a scheduled fault (one run); the ordinary pilots do not establish recovery quality.
- Controlled real-runtime retry and fallback passed. Zero repair-call budget stopped safely without an answer.
- The live drift proposal returned `patch_operations` instead of the required `patch`. Validation rejected it, and the remaining token budget could not accommodate the feedback attempt. No valid proposal reached the supervised approval callback. **Local-patch and supervised acceptance/rejection remain open.** Their attempted live outcomes and exact offline failure/usage replays are preserved; no scripted model response substitutes for success.
- A separate oversized-input probe was rejected with HTTP 400 / `ContextOverflow`: 296,913 requested tokens versus a 4,096 context. No silent truncation occurred in that probe.
- Ollama's loaded-state snapshot confirms Qwen3 8B at 8,192 context using 6,194,766,806 VRAM bytes. No RAM-guard stop occurred. Both full model runs retained their pinned digests; the model store remains on D:.

## Timing and next work

Recorded fresh calls averaged 13.40 s for 4B and 17.61 s for 8B, including model loading; the latter includes the warmup calls that populated its cache. Cooling/interruptions add substantial wall time. Scaling the observed g1 request counts to 60 tasks and three reps gives roughly **10.2 hours of API time across both models**, or about **23.3 hours with an illustrative 20-second wait per fresh call**, before initial cooling and interrupted calls. These are dev extrapolations, not a frozen-grid estimate. Other grids need representative successful recovery measurements; zero observed recovery calls must not be extrapolated as zero cost.

Next: address the 1,500-token completion failures and generation floor through a separately reviewed dev change; make repair-schema feedback concise and unambiguous; demonstrate valid live patches and both supervised choices; then settle F1–F5 and the final secondary context before F6. Do not launch the held-out grids on the strength of these results.

## Evidence and reproduction

See [the batch inventory](../results/devbatch_20261106/README.md), `batch-summary.json`, per-domain/template diagnostics, guard logs and replay comparisons. Original raw sources are preserved at their recorded Git/package hashes; replay metadata distinguishes derived observations from independent inference.

Final offline suite: **615 passed, none skipped**. Phase 1 evidence is unchanged.

From the repository root, use a fresh destination:

```powershell
python tools/replay_dev_records.py --source results/devbatch_20261106/full-g1-qwen35 --cache results/devbatch_20261106/full-g1-qwen35.sqlite --out-dir tmp/verify-primary
python tools/live_dev_acceptance.py --offline --source results/devbatch_20261106/controlled-live --cache results/devbatch_20261106/controlled-live.sqlite --out-dir tmp/verify-recovery
python -m typedflow.eval.audit tmp/verify-primary/runs.jsonl
```

The current prompts/tasks and pinned dependencies are required. Future changes must use the recorded revision or fail on a cache/task mismatch; never silently fetch new inference during replay.
