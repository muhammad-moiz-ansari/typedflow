# Completed 3,000-token dev pilot — 7 November 2026

The authorized GPU-only follow-up is complete. **No research code, task data,
prompts, validators or canonical model settings changed.** The primary Qwen3.5
4B profile retains 8,192 context, temperature zero, thinking disabled and the
existing separately labelled 3,000-token output allowance.

`generation-3000-live-verified` contains all **21 observations**: one dev task
per domain, seven G1 conditions, one repetition. It records **9/21 correct
answers and zero provider-invalid rows**. The matching 1,500-token observations
from the previously completed dev grid also give **9/21**, with the same
per-system success counts:

| System | 1,500 tokens | 3,000 tokens |
| --- | ---: | ---: |
| B0 | 0/3 | 0/3 |
| G1-A | 2/3 | 2/3 |
| G1-A-dag | 2/3 | 2/3 |
| G1-B-dag | 3/3 | 3/3 |
| E0 | 1/3 | 1/3 |
| G1-U2 | 0/3 | 0/3 |
| G1-V2 | 1/3 | 1/3 |

There is no demonstrated benefit from the larger output cap on these three
tasks. They were also used in earlier dev work; this is not held-out evidence
or an estimate of full-set accuracy. No new model-quality tuning follows.

## Integrity, resume and hardware

- All 21 records pass the contract audit: zero errors, 21 explicit dirty-dev-source
  warnings. The source was originally captured before its pending changes were
  committed; its TypedFlow and Sherpa content hashes were verified identical.
  `generation-live-verified-context.json` exposes both the actual later checkout
  and original experiment identity. Run IDs retain that verified original source.
- The initial resume found Ollama stopped and appended 19 connection failures to
  the historical two-row `generation-3000-final` directory. Those observations
  are retained, not scored as model-quality failures or silently overwritten.
  Its original two-row bytes remain in the earlier `raw-snapshots.zip`.
- After starting and verifying Ollama 0.40.4 with `OLLAMA_MODELS=D:\Ollama\models`,
  a fresh output directory reused the same source/profile/cache. Cached earlier
  calls were reused; all remaining missing calls ran locally. This is the complete
  valid pilot described above. No models were downloaded.
- Guard thresholds: 58 C launch, 86 C stop, 2 GiB available RAM. Recorded guard
  peak 75.47 C; no guard stop in the verified run. Models unloaded afterward.
- All 21 final records replay identically in `generation-3000-live-replay`,
  preserving outcomes/versions/usage with **zero fresh inference tokens**.
- `completed-pilot-snapshots.zip` preserves raw evidence and the orchestration
  wrapper across newline conversion. Its separate manifest lists checksums.

Canonical settings, L6/L8 and F1–F6 remain unchanged. This supersedes the earlier
statement that the larger-output diagnostic had not completed; it does not close
Phase 2 or justify running the full held-out grid.
