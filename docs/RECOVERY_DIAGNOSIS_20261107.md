# Phase 1: recorded recovery refusal diagnosis — 7 November 2026

Scope: Nov 7 remaining-work handoff **Phase 1 only**. Started from clean
`dev-moiz` at `2a18f5c134c0e15879324b332764e5ed014aa5bb`, with Python 3.13
and actual sibling Sherpa pinned at `679f4fabd706cff1e4e2455807d0540b55d6f6b8`.
No live inference, model installation, prompt tuning, policy change or held-out
evaluation was performed. Phase 2 acceptance-tool work was not started.

## Finding

The investigated failure is a correct semantic rejection followed by a correct
conservative budget refusal. No behavioral defect was demonstrated in that path.
There was a diagnostic gap: the saved terminal reason did not expose the next
request's input estimate/output reserve versus remaining allowance.

The existing repair prompt already names `patch` and its required operation keys.
The latest failure is not fixed by asking for those keys again. Prompts, schema
validation, estimator, caps, write trust and scheduling semantics remain unchanged.

## Exact source and offline reconstruction

Source: `results/recovery_followup_20261107/compact-context/drift-approved.json`.
This is the separate **512-output-token diagnostic** profile, not the canonical
1,500-token profile. Its cache is `compact-context.sqlite` beside that directory.
The regression copies that cache into fresh test scratch, binds the original
request hashes and original logical usage through `RecordedLLM`, and uses a
transport that fails the test if invoked. The engine is real Sherpa.

The original response, versions, decisions and usage reproduce exactly. The
source outcome remains abstained; a cache hit does not become successful repair.
The derived runtime snapshot is saved at
`results/recovery_diagnosis_20261107/diagnosis.json`; it is a replay, not another
independent model observation. Original records/caches were not changed.

| Observation | Evidence |
| --- | --- |
| Failure | Persistent `list_orders` drift: declared required `orders`, live required `order_list`. |
| Producer | t2 stores the entire tool result under the belief key `orders`. |
| Consumer | t3 `count_items.items` originally reads `orders.orders`. A valid repair reads `orders.order_list`, retaining the producer key. |
| Model operation | `replace_action` on t2, changing `output_key` to `order_list`. t3 still reads `orders.orders`. |
| Validator | V045 at `/transitions/2/action/args/items`: root `orders` no longer exists. Candidate not installed. |
| Retained state | s1, version 0, original spec; belief contains input and customer only. No invalid orders output is published. |
| Actual first-call usage | 1,581 input + 178 output = 1,759 recovery tokens. |
| First preflight | 2,256 estimated input + 512 output reserve = 2,768, fitting 4,000. |
| Feedback preflight | 2,366 estimated input + 512 reserve = 2,878; only 2,241 tokens remain. Refused by 637 tokens. |
| Calls and approvals | One actual repair call, two preflights; no second provider request and no valid candidate reaches approval. |

Actual provider token counts and conservative preflight estimates are deliberately
distinct. The refusal is not a claim that a tokenizer would require exactly 2,878
tokens. Switching to a different estimator or raising a cap is a policy/dev
amendment, not a diagnostic fix authorized in this phase.

## Minimal diagnostic change

`RecoveryBudget` now retains preflight records with purpose, estimated input,
effective controller output reserve, total estimate, actual usage so far,
remaining tokens, call count, usage-known flag, allowed flag and refusal reason.
They are exposed through runtime cost as `recovery_preflights`, including denied
requests. Denied requests do not consume a call or fabricate provider usage.
These fields are not added to model context, so recorded prompts/cache identities
remain stable. Existing explicit estimator/output-reserve injection remains intact.

## Focused acceptance and closure limits

`tests/test_recovery_refusal.py` covers exact second-call fit versus a one-token
shortfall using the provider profile's 512-token reserve; valid consumer-ref
repair; invalid producer edits and invented arguments; retained state/belief,
versions, side effects and recoverability; unknown usage; and exact source replay.
Existing regression checks cover patch operations, write refusal, accounting,
audits/reporting and source/profile/condition resume identities.

```powershell
$env:PYTEST_DISABLE_PLUGIN_AUTOLOAD = '1'
$env:PYTHONDONTWRITEBYTECODE = '1'
tmp/python313/python.exe -m pytest -q tests/test_repair.py tests/test_repair_runtime.py tests/test_ollama_adapter.py tests/test_eval_audit.py tests/test_experiment_runtime.py --basetemp tmp/nov7-phase1-baseline
tmp/python313/python.exe -m pytest -q tests/test_recovery_refusal.py --basetemp tmp/nov7-phase1-focused
tmp/python313/python.exe -m pytest -q --basetemp tmp/nov7-phase1-regression
```

Baseline focused set: 103 passed. New focused cases: 6 passed. Final regression:
619 passed, 1 optional Streamlit module skipped because that extra is not installed
in this Python environment. No model-dependent test was substituted with inference.
Windows asyncio checks run outside the sandbox; provider access remains forbidden.

**Still open:** L6/L8 require a genuinely valid live patch and supervised choices
on an available model host. Models are absent on this machine; those tests are
left for a separately authorized model-host session. Existing negative live
results from both models remain valid evidence. F1–F6, secondary context/output
policy and model adequacy remain team decisions. No live gate is closed by these
scripted tests or this replay.
