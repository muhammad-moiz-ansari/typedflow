# Completed reduced Track A evaluation — 7 November 2026

The user delegated a deadline reduction from three repetitions to one. All
200 frozen tasks, both systems and both local models were retained:
**800 generation observations**, plus 800 exact offline replay duplicates.
Replays are not additional independent samples. The original interrupted
three-repetition attempt is preserved in `../track_a_full_20261107`.

| Profile | Observations | Provider-invalid | Official node F1 S0 / S1 | Official graph F1 S0 / S1 |
| --- | ---: | ---: | --- | --- |
| Qwen3.5 4B, ctx 8192 | 400 | 4 | blocked / blocked | blocked / blocked |
| Qwen3 8B, ctx 8192 | 400 | 0 | .627167 / .625649 | .459567 / .454224 |

Primary failures ended at the output-length limit. Their rows and original
known/unknown usage remain in the evidence. Formal scoring refuses the invalid
primary grid; failed predictions were not silently omitted or assigned invented
scores. The secondary scored all 200 tasks per system with the unchanged official
node/graph CLI; all four families were also scored separately. Its 200 per-task
official outputs per system reproduce the official aggregate means.

The selected 12-task pilot's improvement did not generalize to the secondary's
200-task point estimates: S1 is slightly lower on both official metrics. No
three-repetition, cross-model or confirmatory superiority claim is supported.

Both 400-row grids passed the independent record audit with zero errors and
exact replay of outcomes/response text/logical usage, including failed primary
requests, with zero fresh inference. See `qwen35-audit.json`, `qwen3-audit.json`,
the respective run identities, score status files and official condition outputs.

Generation sources stayed unchanged through main integration. Canonical model
configuration stayed unchanged; the secondary's 8192-context setting was explicitly
approved for Track A. User-approved launch limit was raised to 70 C; 86 C stop
and 2 GiB RAM floor remained. Native model jobs ran sequentially, followed by
CPU-only official scoring with the pinned D-drive matching-model snapshot.
No paid API calls, model downloads for generation, project freeze tag or dev-to-main
merge were performed by these runs.

`run-reduced.ps1` preserves the execution wrapper. To resume it, copy it into the
repository's `tmp/` directory first: it derives repo root from its parent.
Use the recorded source/model/task identities; changed settings must use fresh
output paths. SQLite successes and error ledgers are retained separately.

Raw physical evidence and exact source bytes are saved in `raw-snapshots.zip`;
`raw-snapshot-manifest.json` records checksums, including caches. Setup and
commands are in `docs/TRACK_A.md`. Original 2400-row coverage and repetition-based
claims remain explicitly unfulfilled by this reduced evaluation.
