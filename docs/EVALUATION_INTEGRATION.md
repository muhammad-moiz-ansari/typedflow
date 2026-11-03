# Evaluation integration contract

The product tools, 25 tasks, five manual TFSMs and shared task builder are ready
for integration. CRM and product each have five dev and twenty test tasks.
Scheduling remains a missing domain; the shared builder rejects requests for it
before writing any domain outputs. Use:

```powershell
python -m typedflow.tasks.build_tasks --domains crm product --out-dir tmp/rebuilt-tasks
```

## Executable runtime boundary

After the real runtime finishes, pass the task, terminal kind, final output and
the reset-per-run final store snapshot to `typedflow.eval.oracle.evaluate`.
Persist its `passed` as `outcome.oracle_pass` and keep the diagnostic errors.
Do not use `tests/helpers/mini_exec.py` as the experiment runtime.

The answer schema applies to answer tasks. Correct abstention on an infeasible
task requires terminal `abstained`, no delivered answer and the expected final
side effects (currently none). Side effects compare all final records across
store tables, including extra writes. `set` means set equality (duplicates
ignored); `ordered` means sequence equality. Exact comparisons distinguish
booleans from numbers while treating equal integral JSON numbers equally.

## Run fields required by reporting

In addition to CONTEXT section 10.6, attach task metadata `feasible`, `difficulty`,
`requires_branch`, and an explicit `condition_id` distinguishing experiment,
system, model, representation, fault rate, budget cap and ablation configuration.
Never mix caps or model configurations within a condition. Record:

- `generation`: `parse_valid` (after allowed format repair), `contract_valid`
  (final pre-execution validation), `regenerated`.
- `outcome.runtime_failure`: whether execution failed, independently of whether
  a terminal was reached and independently of answer correctness.
- `cost`: all declared numeric fields, including zeroes; `llm_calls_by_purpose`
  maps purpose to call count. Purpose-specific token and latency logs should
  remain in the full LLM call records when the adapter is integrated.
- `faults_realised` and run-level `recoverable`, not merely the configured fault
  rate. Missing conditional denominators produce `null`, not a fabricated zero.

Build summaries from real recorded runs:

```powershell
python -m typedflow.eval.tables --runs results/g2/runs.jsonl --out-dir results/g2/tables
```

This writes condition metrics, bootstrap success CIs and CSV. `stats.paired_bootstrap`
accepts scalar analysis rows (`task_id`, `rep`, metric), with identical pairing
keys on each side. `mcnemar_majority` requires exactly three binary repetitions
per task. Both functions require callers to select comparable conditions first.
The reporting CLI currently builds success CIs, not all specialised course tables
or automated hypothesis labels. No research conclusions are computed without
the experiment data.

`failure_sampler.export_failures(rows, tasks_by_id, empty_directory)` exports up
to ten failed runs each for TF/E0/B0/R-L, round-robin by domain. It writes full
spec/trace records and TFSM Mermaid structure, plus blank labels for humans.
It refuses a nonempty output directory to preserve labels. Select dev rows only
when using the analysis to improve prompts or tools before v2.

## Outstanding dependencies and next steps

1. Integrate Moiz's provider/cache/token-accounting adapter with the existing LLM
   protocol, including the local-model profiles and Track A text output mode.
2. Integrate real Sherpa compiler/runtime, monitor, faults, repair and budgets.
   These are absent from this branch; manual sanity tests are not runtime evidence.
3. Add scheduling tasks/manual workflows before the 60-test-task experiment grid.
4. Implement system orchestration, shared initial-plan caching, matched-attempt
   controls and R-S/R-L adapters against the actual runtime/provider interfaces.
5. Provision the official WorfEval environment/cache on D:, run dev pilots and
   measure throughput before freezing or launching the full local-model grid.
6. Run experiments and paired comparisons; produce specialised gap/baseline/
   representation tables and plots, then human failure labelling.

No paid API calls, live Phase 2 experiment outcomes, freeze tag or main merge
are included in these commits. See `TRACK_A.md` for official scorer prerequisites.
