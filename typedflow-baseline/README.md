# TypedFlow Phase 1 Baseline

TypedFlow is a Phase 1 baseline for generating, structurally validating, and executing agent workflows. It includes deterministic fixtures that run without an API key and a tested Gemini live-model runner. Workflow data classes are implemented; complete input/output value-type enforcement remains planned.

## What the baseline demonstrates

- A typed JSON workflow contract.
- Static checks for duplicate nodes, unknown tools, missing arguments, invalid references, cycles, and unreachable nodes.
- A deterministic local tool environment.
- End-to-end execution with trace logging.
- Optional retry and tool-substitution recovery.
- Initial evaluation over six workflow cases.
- Metrics for validity, execution success, recovery, tool calls, and latency.

## Quick start

Use Python 3.11 or later. The baseline has no third-party runtime dependencies.

```powershell
python -m unittest discover -s tests -v
python scripts/run_baseline.py
```

The evaluation writes `results/baseline_results.json` and prints a summary table.

## Optional model provider

`typedflow/generator.py` contains `OpenAICompatibleGenerator`. Configure `OPENAI_API_KEY`, `OPENAI_BASE_URL`, and `OPENAI_MODEL` before using it. The deterministic baseline remains the default so that evaluation is reproducible and does not incur API cost.

## Real model feasibility batch

The live runner supports native Ollama and Gemini APIs. It sends natural-language tasks and tool descriptions to the model, validates the returned workflow, executes only local read-only tools, and checks the output against a fixed oracle. Raw requests, responses, token counts, timing, and traces are saved to a new JSON results file. Existing evidence is never overwritten by default.

```powershell
python scripts/run_live_model.py --provider ollama --model llama3.2:1b
```

For Gemini, copy `.env.example` to `.env`, then put the key in that local file as `GEMINI_API_KEY=your-key`. The default model is the tested `gemini-3.5-flash-lite`; `GEMINI_MODEL` or `--model` can override it. The runner reads this file automatically; no additional package is required. `.env` is excluded by `.gitignore`.

```powershell
python scripts/run_live_model.py --provider gemini --output results/live_gemini_35_repeat.json
```

The five cases in `data/live_tasks.json` are development tasks, not a held-out scientific benchmark. JSON output mode is enabled. At most one regeneration is permitted after validation or execution failure; expected answers are not sent in repair feedback. These pilot results establish model integration and expose failures but do not establish a research improvement.

### Recorded live results on October 15 2026

The primary run in `results/live_gemini_35.json` used `gemini-3.5-flash-lite`. All five tasks parsed, passed the existing structural validator, executed the local tools, and matched exact expected outputs on their first attempt. The run used five model calls, 2,143 input tokens, 1,617 output tokens, and 17 local tool calls. Mean request latency was 2.163 seconds. Raw responses, token metadata, workflow graphs, oracle outputs, and traces are included in that JSON file.

`results/live_gemini_31.json` is a secondary five-task pilot with `gemini-3.1-flash-lite`; it also passed all five tasks. `results/live_ollama.json` preserves the local `llama3.2:1b` run, which returned JSON but no structurally usable workflows on these prompts. `results/live_gemini.json` records a failed service check against the 2.5 endpoint (HTTP 404); it is not a valid model-quality evaluation. The separate one-task 3.1 probe is excluded from the five-task results.

To rerun without overwriting recorded evidence:

```powershell
python scripts/run_live_model.py --provider gemini --output results/live_gemini_35_repeat.json
```

## Repository structure

```text
typedflow-baseline/
  data/                  Initial evaluation cases
  results/               Generated baseline measurements
  scripts/               Reproducible evaluation entry point
  tests/                 Deterministic component tests
  typedflow/             Workflow schema, validator, executor, tools, metrics
```

## Phase 1 interpretation

The structural evaluation dataset is selected and materialized separately in
[`data/worfbench`](data/worfbench/README.md): 200 unique tasks, 50 per scenario
family, with pinned upstream revision, selected IDs, seed, and source/task hashes.
Use `scripts/prepare_worfbench.py` to reproduce the selection. No model generation
or WorfEval scores on this larger subset are claimed.

The baseline validates technical feasibility, including live LLM-generated workflows. It is not the final proposed system. Complete tool input/output contracts, WorfBench evaluation, budget-aware graph repair, fault injection, Sherpa integration, and research comparisons remain planned. Current recovery uses predefined retry/fallback behavior, not LLM-guided graph repair.

## Required student actions before submission

1. Review the code and report, and rewrite submission prose yourselves as required by the course.
2. Add the supervisor as a collaborator if the repository is private.
3. Have every group member make genuine, meaningful commits. Do not fabricate commit history.
4. Run the baseline on the submission machine and retain the generated results.
5. Add the final repository URL to the Phase 1 PDF.
