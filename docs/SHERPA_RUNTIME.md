# Phase 2: Sherpa execution

`typedflow.runtime.agent.run_workflow` executes a TFSM or DAG using the pinned
Sherpa engine. No model is involved in execution. For example:

```python
import json
from pathlib import Path

from typedflow.runtime.agent import run_workflow
from typedflow.validator.tfsm import validate

task = json.loads(Path("data/tasks/crm/dev.jsonl").read_text().splitlines()[0])
spec = json.loads(Path("typedflow/baselines/manual/crm_order_count.json").read_text())
assert validate(spec, task).valid
result = run_workflow(spec, task["inputs"], task=task)
print(result.terminal, result.final_output, result.final_store)
```

Use Python 3.11–3.13: the pinned Sherpa package excludes Python 3.14. With the
sibling checkout at `d51caa2c50f98d70acab472951d7f2b0065fbd47`, the documented
local dependency installation is `python -m pip install -e ../sherpa/src`.
Alternatively, install the root package's pinned `sherpa` extra.

## Execution contract

- `compile_tfsm` builds `SherpaStateMachine` transitions with bound `BaseAction`
  callbacks and a real `Belief`. Literals and references are copied before tool
  calls; `input.*` cannot be replaced by an action output.
- `GuardedPolicy` scans only exact-source transitions, in declaration order,
  stopping at the first true guard. It fires native events. It deliberately
  avoids Sherpa's `get_actions`, which probes all candidate guards and uses
  prefix matching for source states. This preserves TFSM short circuiting.
- Static validation is an explicit caller step. Execution always checks the
  spec's structural shape, task inputs, allowed tools and tool input/output
  schemas. The existing DAG compiler feeds the same executor. Empty DAGs are
  adapted to the documented abstention semantics at this boundary.
- `RunResult` contains terminal kind, final output, state, failure reason,
  runtime-failure flag, transition trace, belief and final store snapshots.
  Terminal success does not determine oracle correctness. Pass these snapshots
  to Raahim's oracle after that integration is available.
- Each `run()` creates fresh execution state and resets the catalog store. A
  process-local lock serializes these runtimes because the catalog store is
  global. `async_run()` uses the same synchronous tools and loop; it does not
  provide parallel execution.
- Step limits allow a terminal reached on the last permitted transition. Visit
  limits are checked before an action would enter an over-visited destination.
- A failed tool or invalid output leaves the machine at its source; invalid
  output is not published. A tool may already have written to the store before
  output validation fails. Those writes remain visible in the final snapshot;
  automatic rollback, retry, repair and safe replay are later phases.

## Verification and upstream import issue

Run `python -m pytest -q tests/test_sherpa_runtime.py` in a supported environment
with Sherpa installed. The tests use actual engine classes and local tools.
The generated-plan acceptance test uses a stub LLM; it is not live model evidence.

The pinned fork's `sherpa_ai/output_parsers/citation_validation.py` calls
`nltk.download("punkt_tab")` at import time, reached through eager agent imports.
These workflows do not use citation validation. The test module suppresses only
that download during import; it does not replace any runtime classes or methods.
This remains a Sherpa follow-up: remove the eager download and make the citation
resource an explicitly provisioned optional dependency. No sibling source was
changed. Application imports can still attempt that upstream download until the
fork is fixed or its optional resource is provisioned separately.

This session used Python 3.13.12 and import dependencies under ignored `tmp/`,
with the pinned sibling source on its import path. Reproduce here using:

```powershell
$env:PYTEST_DISABLE_PLUGIN_AUTOLOAD = '1'
$env:PYTHONDONTWRITEBYTECODE = '1'
tmp/python313/python.exe -m pytest -q tests/test_sherpa_runtime.py --basetemp tmp/phase2-focused-final
tmp/python313/python.exe -m pytest -q --basetemp tmp/phase2-suite-final
```

Windows asyncio creates internal loopback sockets; a restricted sandbox can
hang during socket-pair creation. The real asyncio integration check was run
outside that sandbox. No model or external API was called by those tests.
