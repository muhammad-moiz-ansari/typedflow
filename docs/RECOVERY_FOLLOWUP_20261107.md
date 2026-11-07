# Recovery follow-up — 7 November 2026

**Later update:** the authorized GPU-only 3,000-token pilot is now complete:
21 observations, 9 correct, zero provider errors, identical matching-baseline
success counts and exact offline replay. See
`../results/recovery_followup_20261107/COMPLETED_PILOT.md` for the fresh valid
directory and preserved connection-failure resume. The account below describes
the earlier interrupted attempts; canonical profiles and code are unchanged.

This is a separately labelled, dev-informed follow-up to the completed bounded
batch. It does not extend the original two generation-tuning rounds or change
held-out data, validator decisions, patch schemas, recovery budgets or attempts.

## Implementation

- Repair instructions name the required `patch` array and operation-object keys;
  distinguish tool parameters from result/store fields without a task answer.
- Regeneration feedback uses a bounded schema error message/path rather than
  jsonschema's complete schema dump. Full errors remain in decision diagnostics.
- When the complete small spec is present, neighborhood focus is represented by
  transition IDs into it. Every focused state/action remains available, without
  repeating the same graph. Large specs retain the existing neighborhood graph.
- The controlled acceptance tool accepts explicit model/config arguments; its
  defaults and canonical model roles are unchanged.
- The canonical runner refuses resumed rows from a different source, profile,
  task/condition grid or repetition set, and validates saved records before
  appending. Interrupted runs on the same revision/settings still resume.

## Observed results and limits

Evidence: `results/recovery_followup_20261107/`.

| Directory | Interpretation |
| --- | --- |
| `live` | Initial attempt found the local Ollama server stopped; preserve transport failures, not model-quality evidence. |
| `server-ready` | 4B, explicit patch-format prompt: schema-valid but semantically wrong patch; no second call fits the remaining budget. |
| `consumer-hints` | 4B with general consumer-reference explanation: wrong patch remains. |
| `secondary` | 8B, separately labelled 8,192-context profile: wrong patch remains. |
| `repair-512` | 4B, separate 512-output-token dev profile: wrong patch and second-call budget refusal remain. |
| `compact-context` | Final lossless context representation, 512-output-token dev profile: wrong patch remains. |
| `compact-context-replay` | All five final controlled cases replay with matching outcomes, versions and logical usage; zero fresh inference. |
| `generation-3000` | Earlier 3-row partial run; RAM guard stopped at 0.85 GiB. |
| `generation-3000-final` | Final-source 2-row partial run; RAM guard stopped at 1.99 GiB. Not a completed 21-row comparison. |
| `generation-partial-replay` | Both final-source partial rows replay identically with zero fresh inference. |

Every completed controlled set passes retry, fallback and zero-call-budget safe
stopping. Both drift cases fail: the model changes the producer's `output_key`
or invents an argument rather than correctly updating the downstream consumer.
The validator refuses installation, and the unchanged token budget refuses a
second call. Neither supervised choice reaches a valid patch proposal. L6/L8
remain open; these are controlled manual-workflow cases, not ordinary generated
plan successes. Approval choices are scripted user choices, not model responses.

The canonical output allowance remains 1,500. A 512-token dev repair profile
and a 3,000-token dev generation profile are diagnostics only. Smaller repair
allowance and compact context did not demonstrate successful recovery. No
generation-quality claim follows from the interrupted 3,000-token trials.

Tests cover bounded schema feedback, unchanged rejection of `patch_operations`,
validation-guided retry with a declared small output reserve, complete graph
availability and refusal of mixed-revision resume without modifying evidence.
The production conservative token estimator is retained; observed provider token
counts are recorded separately from preflight estimates.

Final offline suite: **618 passed, none skipped**. Both final-source partial
generation and offline replay audits report zero record-contract errors (two
explicit dirty-development-source warnings each). The earlier complete batch
remains the source for full dev-set comparisons.

Hardware guards remain 58 C launch / 86 C stop / 2 GiB available RAM. No model
download, paid inference, model-role change, held-out run, tag or merge occurred.
The next step is the concrete team review in `FREEZE_DECISIONS_RAAHIM.md`, not
another unbounded laptop tuning loop.
