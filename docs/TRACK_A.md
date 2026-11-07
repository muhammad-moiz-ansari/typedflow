# Track A implementation and prerequisites

`typedflow.eval.worfbench` verifies the frozen subset manifest in
`typedflow-baseline/data/worfbench`, without modifying Phase 1 evidence. Official
source: https://github.com/zjunlp/WorfBench at
`38a6455557128dffceae9a08ffd745f04a4a9d03`.

`official_messages` executes the unchanged upstream `build_message` function
with the upstream two-shot examples. It reconstructs the excluded final
assistant slot without its reference answer. S0 uses this prompt unchanged;
S1 adds at most one regeneration with up to 15 structural issues. Track A uses
textual Node/Edges output: the eventual provider adapter must disable JSON mode.
This differs intentionally from the executable-track model profile's JSON mode.

`validator.worfbench` checks format, contiguous node ids (the official parser is
positional), nonempty nodes, edge endpoints, cycles, START-to-END coverage and
whole allowed-tool names in function-calling nodes. Tool lists come exclusively
from the task input, parsed as Python literals, never reference workflows.
This check cannot prove semantic correctness or detect an additional invented
tool in a node that also mentions an allowed tool.

`export_official_inputs` exports aligned predictions/references for one condition.
`score_official` invokes the unchanged official `node_eval.py` twice, with
`--eval_type node` and `--eval_type graph`. It records the commit, matching model,
upstream default threshold 0.6 and input hashes. Results retain the official
node/graph names; no homemade scorer replaces them. The caller supplies an
environment with upstream dependencies and `all-mpnet-base-v2`. Dependency/model
installation is separate; configure its model cache on D: before downloading.
The upstream CLI can fail on malformed/cyclic graphs; such failures propagate
and must be recorded rather than silently filtering predictions.

## Implemented runner and official scoring (7 November)

`python -m typedflow.eval.track_a run` is the isolated Track A runner. It uses
the existing Ollama adapter in **text** mode with a separate SQLite scope/cache.
Identical S0/S1 first requests share their first response, including errors;
independent repetitions retain `seed_base + rep`. The official prompt and examples,
structural validator and one-regeneration S1 policy are unchanged.

Every row records prompts, response text, actual usage/unknowns, cache hits,
validation issues and provider errors. Full task/profile/source identities live
in `identity.json`; changed settings/source cannot resume that directory. Rows
flush individually. Offline cache misses stop without fabricating observations;
`--replay-source` also replays recorded errors without fresh inference. A failed
S1 regeneration retains its first response in `llm_calls`.

`typedflow.eval.track_a_score` exports every selected observation and invokes the
unchanged upstream `node_eval.py` for node and graph metrics. It converts CLI
paths to forward slashes because the upstream script splits paths on `/`.
The pinned local matching model is checksum-verified, GPU visibility is disabled,
and model downloads are disabled during scoring. An official failure is saved
with no fabricated score; later conditions are still attempted. Use this portable
frontend, rather than the legacy direct `worfbench.score_official` path wrapper,
on Windows (`track_a score` also uses that legacy wrapper). No incomplete/provider-invalid
grid is silently filtered for scoring.

The local isolated scorer is `D:\TypedFlow\venvs\worfbench`, with CPU-only
torch 2.8.0 and `requirements-track-a.txt`. Its exact resolved dependencies are
saved with evidence. The matching-model cache remains under
`D:\huggingface_cache\hub`; `matching-model.json` records the exact revision
and file hashes. Scoring does not alter the runtime environment used by Moiz.

## Reproduction

From the repository root, use fresh evidence paths and an unchanged checkout:

Exact source identities use physical source bytes. For a fresh clone, use
`git -c core.autocrlf=false clone ...` to preserve the recorded LF source bytes;
newline conversion otherwise fails closed as a source mismatch. Raw source and
evidence snapshots are also retained in the pilot package.

```powershell
# An upstream checkout must be clean at the required commit.
git clone https://github.com/zjunlp/WorfBench tmp/worfbench-upstream
git -C tmp/worfbench-upstream checkout 38a6455557128dffceae9a08ffd745f04a4a9d03

# CPU scorer setup, isolated from the project environment.
python -m venv D:\TypedFlow\venvs\worfbench
$env:PIP_CACHE_DIR='D:\TypedFlow\pip-cache'
D:\TypedFlow\venvs\worfbench\Scripts\python.exe -m pip install torch==2.8.0 --index-url https://download.pytorch.org/whl/cpu
D:\TypedFlow\venvs\worfbench\Scripts\python.exe -m pip install -r requirements-track-a.txt
$env:HF_HUB_DISABLE_XET='1'
D:\TypedFlow\venvs\worfbench\Scripts\python.exe tools/prepare_track_a_scorer.py --cache-dir D:\huggingface_cache\hub --revision e8c3b32edf5434bc2275fc9bab85f82640a19130 --out results/MY_TRACK_A/matching-model.json

# Explicit 12-task pilot (3 per family), one repetition, S0 and S1.
.venv\Scripts\python.exe tools/gpu_guard.py --start-max 58 --kill-at 86 --min-free-gib 2 -- .venv\Scripts\python.exe tools/track_a_live.py run --upstream tmp/worfbench-upstream --per-family 3 --reps 1 --cache results/MY_TRACK_A/primary.sqlite --out-dir results/MY_TRACK_A/primary --allow-live

# Exact offline successful-response replay; add --replay-source for recorded errors.
.venv\Scripts\python.exe -m typedflow.eval.track_a run --upstream tmp/worfbench-upstream --per-family 3 --reps 1 --cache results/MY_TRACK_A/primary.sqlite --out-dir results/MY_TRACK_A/replay --replay-source results/MY_TRACK_A/primary

# Official CPU node/graph scores, model hash checks, every condition retained.
.venv\Scripts\python.exe -m typedflow.eval.track_a_score --upstream tmp/worfbench-upstream --runs-dir results/MY_TRACK_A/primary --out-dir results/MY_TRACK_A/scores --matching-manifest results/MY_TRACK_A/matching-model.json --python D:\TypedFlow\venvs\worfbench\Scripts\python.exe

# Add --by-family for additional official per-family scores.
.venv\Scripts\python.exe -m typedflow.eval.track_a_audit results/MY_TRACK_A/replay --compare-source results/MY_TRACK_A/primary --out results/MY_TRACK_A/audit.json
```

The complete planned grid drops `--per-family` and uses `--reps 3`: 1,200 rows
per model, **2,400 across both models**, before considering any project-wide
scope amendment. Run models sequentially, with separate output/cache paths and
explicit profiles. The 8,192-context secondary pilot uses its existing labelled
dev profile; it does not silently change the canonical 4,096 context setting.

See `results/track_a_20261107/README.md` for actual pilot results and limitations.
Pilot observations and offline replays are not full benchmark results or extra
independent samples. The full grid and final research conclusions remain open.

## B0 prompt comparison

The executable B0 prompt is an adaptation, not the official S0 baseline. The
official prompt describes subtasks, precedence and START/END edges in text,
with source-specific two-shot examples. Current `b0_dag.md` instead constrains
each node to a tool call and requires typed `tfdag/1` JSON with argument refs;
it has no official two-shot examples. Report this difference explicitly and
do not pool executable B0 scores with structural S0 scores. Basit's prompt is
unchanged pending the team freeze decision.
