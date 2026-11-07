# R-L: LangGraph baseline

R-L uses the real pinned `langgraph.prebuilt.create_react_agent`, version `v1`,
recursion limit 40, sequential tool execution, at most 20 policy calls and 20
tool invocations per run. Dependencies are isolated in `requirements-rl.txt`;
the existing project/runtime packages were not upgraded. The prebuilt component
is pinned alongside the runtime because a newer resolver-selected prebuilt
required runtime APIs absent from 1.0.5. `pip check` passes.

The planned factory is deprecated upstream but remains available in the pinned
version. Its [official API](https://reference.langchain.com/python/langgraph.prebuilt/chat_agent_executor/create_react_agent)
documents the ReAct loop and recursion behavior. No migration to a different
agent factory or bespoke imitation loop is claimed.

## Model protocol and fairness

The existing local adapter returns text/JSON, rather than native LangChain tool
messages. `PolicyModel` bridges this through explicit JSON `tool_calls` or `final`
decisions. LangGraph itself chooses the graph routing and executes its ToolNode;
the model chooses tool names, literal arguments, retries and its final answer.
The bridge supplies no reference plan/answer, TFSM generation, validator-guided
regeneration or deterministic retry/fallback. Original model responses and
request/usage records are saved. The JSON bridge is a declared protocol choice,
not a claim that native Ollama function-calling was benchmarked.

Tasks expose only objective, inputs and output schema, plus their actual allowed
tool contracts. Reference fields are used only by the shared post-run oracle.
Compatible declared alternates are exposed using the same schema-equality rule
as `RecoverySession`, so free-form recovery is not deprived of TF's backup tools.
Tools use the shared `ExecutionMonitor`, deterministic `FaultConfig`, catalog,
schema checks and `WriteSafety`. Failure observations include actual observed
output/live contracts, as available to TypedFlow recovery; the model can reason
about them. No schema/graph is automatically corrected.

Tool calls are serialized (`max_concurrency=1`) so fault indices and writes are
deterministic. A per-tool logical transition identity refuses changing a completed
write's arguments; identical audited retries are allowed. Current tasks require
at most one logical write per tool. More general multi-write tasks require an
explicit identity-policy extension, not disabling the shared write safeguard.

## Runner and reproduction

```powershell
.venv\Scripts\python.exe -m pip install -r requirements-rl.txt
.venv\Scripts\python.exe -m pytest tests/test_langgraph_baseline.py tests/test_rl_runner.py -q

# Dev pilot: one task/domain, both fault rates, one rep = six observations.
.venv\Scripts\python.exe tools/gpu_guard.py --start-max 70 --kill-at 86 --min-free-gib 2 -- .venv\Scripts\python.exe tools/rl_live.py --limit-tasks 1 --rates 0 .25 --reps 1 --cache results/MY_RL/pilot.sqlite --out-dir results/MY_RL/live --allow-live

# Exact replay with saved provider failures and original logical usage.
.venv\Scripts\python.exe -m typedflow.eval.rl_run --limit-tasks 1 --rates 0 .25 --reps 1 --cache results/MY_RL/pilot.sqlite --out-dir results/MY_RL/replay --replay-source results/MY_RL/live
```

The runner is offline by default and rejects changed source/profile/grid on
resume. Successful requests use the shared SQLite adapter cache; errors use the
recorded failure ledger on exact replay. Unknown usage remains unknown. No extra
format-repair call or response correction is added. Cache misses stop offline
evaluation rather than silently generating new observations.

Every row includes final output/store, oracle result, policy requests/responses,
tool calls, realised/rejected faults, failure records, effective limits, framework
versions and source/model/task identity. Logical and fresh tokens are separate;
policy calls are counted under `policy`, not mislabeled as TF recovery calls.
The dedicated `rl/1` evidence schema is separate from executable TFSM run records;
integration into the combined `base` comparison/table remains a distinct step.

Held-out execution requires the project freeze at HEAD or an explicit unfrozen
override; no held-out runs are implied by a dev pilot. Full `base` comparisons,
manual M0/M1 controls and confirmatory statistics are not closed by these checks.

The dedicated R-L CI workflow installs its pinned optional dependencies and runs
the framework/runner tests without API keys. Synthetic policy replies in tests
verify framework plumbing only; they are not live-model performance evidence.
