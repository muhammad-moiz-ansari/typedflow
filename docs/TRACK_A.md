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

No official scores or live Phase 2 benchmark results have been produced yet.
Remaining integration: provider/cache adapter, model/digest metadata in the run
writer, pilot and runtime estimates, official scorer dependency provisioning,
and full S0/S1 runs. A clean source checkout and deterministic mock tests do not
count as a live benchmark run.

## B0 prompt comparison

The executable B0 prompt is an adaptation, not the official S0 baseline. The
official prompt describes subtasks, precedence and START/END edges in text,
with source-specific two-shot examples. Current `b0_dag.md` instead constrains
each node to a tool call and requires typed `tfdag/1` JSON with argument refs;
it has no official two-shot examples. Report this difference explicitly and
do not pool executable B0 scores with structural S0 scores. Basit's prompt is
unchanged pending the team freeze decision.
