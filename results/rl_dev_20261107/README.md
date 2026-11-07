# R-L baseline: implementation and dev validation — 7 November

The actual pinned LangGraph ReAct baseline is implemented and tested. The final
dev grid is **15 tasks × two fault rates × one repetition = 30 observations**.
This is not a held-out `base` experiment or a completed Phase 2 claim.

## Final dev results

| Domain | Correct at 0 faults | Correct at .25 faults |
| --- | ---: | ---: |
| CRM | 1/5 | 0/5 |
| Product | 0/5 | 0/5 |
| Scheduling | 1/5 | 1/5 |

Descriptive correct answers: **3/30 attempted**. Three scheduling observations
have provider-invalid Ollama HTTP 500 token-repeat failures: earliest booking at
both rates and preferred-room booking at .25. These rows and unknown usage are
retained, not dropped, scored as correct, or replaced. Formal comparisons remain
blocked by provider-invalid data and unresolved project freeze/policy gates.

Eleven fault events were realised: persistent_error 5, schema_drift 3,
malformed_output 1, unavailable 1, timeout 1. These event totals are not eleven
independent runs or successful recoveries. All final outputs and side effects
were judged by the shared oracle after agent execution.

There are 73 logical policy calls in the full grid and 42 additional fresh calls;
matching final-pilot calls are reused from the copied cache. Effective limits:
recursion 40, policy calls 20, tool calls 20, serialized tool execution. Primary
Qwen3.5 4B uses the canonical 8192 context / 1500 output profile. No paid API use,
new model download, held-out inference or prompt/answer tuning occurred.

## Tool parity and retained revisions

- `live` / `replay`: initial three-task pilot, 3/6 correct. It omitted compatible
  declared backup tools available to TypedFlow recovery. It is diagnostic only,
  not an eligible cross-system comparison.
- `parity-live` / `parity-replay`: fixed capability parity, six observations,
  2/6 correct. The same schema-equality rule as RecoverySession exposes declared
  backups. The baseline still chooses its own tools/retries/final output; no
  fixed repair, TFSM validator or reference answer was added.
- `full-dev` / `full-dev-replay`: unchanged final baseline over all 15 dev tasks.
  This is the final dev evidence set; do not pool it with the overlapping pilot
  observations or any replay duplicates.

All 30 final observations replay with identical output/store/oracle, tool calls,
faults, failure classification and original logical usage. Fresh inference on
replay is zero, including the three recorded provider failures. The builder
checks unique run IDs, source/grid identities, prompt hashes and rep metadata.
Raw JSON/source bytes and SQLite checksums are preserved across Git newline
conversion in `raw-snapshots.zip` / `raw-snapshot-manifest.json`.

## Verification and use

- Full integrated regression: **678 passed, one optional plotting module skipped**.
- Final focused tests: **12 passed**, including provider-error replay/unknown
  usage, real three-domain tool execution, fault retry/drift observations, write
  safety, policy/tool caps, reference isolation, strict resume and exact replay.
- Pinned packages in `requirements-rl.txt`; existing LangChain/runtime dependencies
  were retained, and `pip check` passed. Expected upstream deprecation warnings
  are recorded; the planned actual `create_react_agent` factory is used.
- Source/protocol details and commands: `docs/RL_BASELINE.md`. The JSON policy
  bridge is explicitly disclosed; native Ollama function-calling is not claimed.
- Reproduction uses an unchanged source checkout; use `core.autocrlf=false` when
  cloning to preserve byte-based source fingerprints, or materialize the saved
  raw source snapshot in a dedicated reproduction checkout.

Remaining: integrate R-L with manual M0/M1 in the combined `base` comparison,
settle frozen settings/policies, and run any explicitly approved held-out grid.
No formal TF-versus-R-L conclusion is drawn against differently versioned prior
TF dev evidence. Model adequacy and overall course submission remain separate.
