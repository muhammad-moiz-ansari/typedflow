# Phase 7: supervised runs and recorded inspection

**Nov 7 setup update:** the pinned Sherpa now imports without NLTK downloads;
production CLI/evaluator/pilot suppression has been removed after direct offline
import tests. The viewer supports current `runtime`-wrapped acceptance/diagnosis
records as well as the older formats. See
[the Phase 3 review](INSPECTOR_SETUP_REVIEW_20261107.md) for supported setup,
desktop/narrow evidence and the remaining Mermaid/browser/hosted-CI decisions.
Earlier implementation notes below describe historical behavior where noted.

Use a supported Python environment with this checkout and the pinned Sherpa extra
for execution. Inspection alone needs no Sherpa, models, credentials or network.
The examples below use the existing scratch Python 3.13.12 environment. Run from
the repository root. Choose fresh output paths; recordings are never overwritten.

## Reproduce the offline drift demo

```powershell
$env:PYTHONDONTWRITEBYTECODE = '1'
tmp/python313/python.exe -m typedflow.demo --out-dir tmp/phase7-demo-review
tmp/python313/python.exe -m typedflow.cli inspect tmp/phase7-demo-review/approved.json --show
tmp/python313/python.exe -m typedflow.cli inspect tmp/phase7-demo-review/rejected.json --show
```

This executes the actual pinned Sherpa engine and catalog tools. A scripted
provider supplies the existing manual CRM order-count plan and a repair replacing
`orders.orders` with `orders.order_list`. The real SHA-256 fault injector selects
persistent `list_orders` schema drift. The demo deterministically chooses the
first repetition whose draws introduce that drift without other first-call faults;
the exact configuration is recorded in its manifest. This selection is **demo
selection, not an experimental sample**. No schedule function or runtime is mocked.

`approved.json` records both workflow versions, validation reports, structural
diff, failures, repair decision, explicit scripted approval, trace, usage and
successful final output `{"count": 4}`. `rejected.json` records the validated
candidate but retains only version 0, withholds the output and abstains with
`approval_rejected`. Tokens are synthetic and clearly labeled. The fixture-based
reference comparison is outside prompts and is not the team experiment oracle.
`task.json` contains only task inputs/capabilities/schema/objective/ID, without a
solution. A manifest captures source and Sherpa hashes.

For an actual console approval prompt using the same offline provider:

```powershell
tmp/python313/python.exe -m typedflow.demo --decision prompt --out-dir tmp/phase7-demo-prompt-review
```

Enter `y` or `yes` to approve; all other answers reject. EOF, interruption and
approval-service errors fail closed. You can inspect the resulting `prompt.json`.
The demo records approval provenance so a scripted approval cannot be mistaken for
a person approving it. Saved evidence from implementation is under
`results/phase7_demo/`; inspect it without executing anything:

```powershell
tmp/python313/python.exe -m typedflow.cli inspect results/phase7_demo/approved.json --show
tmp/python313/python.exe -m typedflow.cli inspect results/phase7_demo/rejected.json --show
```

## CLI run path

`typedflow run` accepts either `--task task.json` or the CONTEXT 9.7 objective/
inputs interface with explicit `--allowed-tools` and `--output-schema`. It prints
live trace events, each workflow version's validation report and Mermaid source,
diffs, usage and final outcome. `--show` adds full workflow JSON. `--out` saves a
record. Exit codes: 0 successful execution, 1 abstained/failed/invalid generation,
2 argument/file/config errors. Success means runtime completion, not an oracle
claim. An offline provided-spec example is:

```powershell
tmp/python313/python.exe -m typedflow.cli run --domain crm --task results/phase7_demo/task.json --spec typedflow/baselines/manual/crm_order_count.json --recovery fixed --supervised --show --out tmp/phase7-provided-run.json
```

Without `--spec`, generation uses the existing validation/format-repair pipeline.
`--recovery none|fixed|model` selects the runtime policy; default `model` needs a
provider even with a provided spec. With `--model`, the default is **cache-only**;
`--allow-live` explicitly enables local Ollama inference. Requests use the
`interactive-live-v1` cache namespace, separate from experiment/stub entries.
No paid provider is supported. Supplied task solution/oracle fields are discarded
before generation, execution and recording. Capabilities are explicit; loading a
domain does not implicitly grant every tool.

`--supervised` asks before installing any changed recovery workflow, including
automatic compatible fallback and full replanning. Deterministic same-spec retry
does not need approval. The callback receives a copy of the original and proposed
spec, diff, validation, resume state and invalidations only after static/live
contract validation, replay safety, native compilation and run-wide limits pass.
Rejection/error leaves the original machine, spec versions and belief installed
and abstains. Earlier tool side effects are not rolled back. Supervision is a gate
for workflow changes, not an approval of every initial tool call. Model generation
and recovery usage are still counted on rejection.

The injectable boundary is `RepairController(..., approval_callback=callback)`;
the callback must return the literal `True`. `interactive.execute(...,
supervised=True, approval_callback=callback)` requires a callback explicitly.
Experiments never pass one, retain their existing non-interactive behavior and do
not inherit console input.

## Optional inspector

Install into your supported environment when needed:

```powershell
python -m pip install -e ".[inspector]"
python -m streamlit run app/inspector.py
```

Choose a local JSON/JSONL path or upload a recording, then select a run. Workflow
versions appear side by side with locally rendered Graphviz previews and Mermaid
`stateDiagram-v2` source, validation and diffs. The viewer also shows trace,
failures, recovery decisions/approvals, outcome, call usage and metadata. Local
Graphviz previews avoid fetching a Mermaid renderer/CDN; Mermaid source can be
copied to a Mermaid-capable Markdown viewer. Guard details and argument changes
remain available in full spec JSON/diffs even when graph topology is unchanged.

The inspector supports Phase 6 JSONL and earlier wrapped runtime records. Missing
optional fields have explicit empty/not-recorded messages. Missing files, malformed
JSON and bad record shapes show errors. The CLI requires `--run <id>` for multi-run
JSONL and never silently chooses a run. Neither inspector executes loaded code,
renders recording text as HTML, or calls an LLM.

## Future live path — not run in this session

First complete the pinned JSON/text smoke checks in `EXPERIMENT_INTEGRATION.md`.
Export the canonical profile file without switching branches:

```powershell
git show origin/dev-raahim:configs/models.yaml | Set-Content -LiteralPath tmp/phase7-models.yaml -Encoding utf8
```

When local inference is authorized and the models are installed, start with a
zero-fault dev run and fresh cache/output, then supervised fault recovery:

```powershell
tmp/python313/python.exe -m typedflow.cli run --domain crm --task results/phase7_demo/task.json --models tmp/phase7-models.yaml --model qwen35 --allow-live --supervised --show --cache tmp/phase7-live-qwen35.sqlite --out results/phase7_live_qwen35_zero_v1.json
$demoRep = (Get-Content results/phase7_demo/manifest.json -Raw | ConvertFrom-Json).fault_config.rep
tmp/python313/python.exe -m typedflow.cli run --domain crm --task results/phase7_demo/task.json --models tmp/phase7-models.yaml --model qwen35 --allow-live --supervised --fault-rate 0.25 --rep $demoRep --cache tmp/phase7-live-qwen35.sqlite --out results/phase7_live_qwen35_drift_v1.json
```

Repeat sequentially for `--model qwen3` with its own cache and fresh output paths.
This schedule produces the intended drift for the manual demo's tool sequence; a
model-generated plan may call different tools and realize different faults.
Without `--allow-live`, identical requests can replay an existing interactive
cache; a miss is recorded as a generation/recovery error, without provider access.
Changes in approvals can change later prompts and cause an offline miss.

Pending live tests are model compatibility/context ceilings, actual token/latency
measurements, repair/replan quality and supervised end-to-end live replay. Manually
review the browser's layout/diagram rendering and file-upload interaction on the
target machine. This phase does not authorize full experiments; Phase 6's team
integration/freeze/budget/fault-policy decisions still apply. The pinned Sherpa
import-time NLTK issue is now fixed: direct offline imports pass and redundant
production CLI/evaluator/pilot suppression has been removed.
