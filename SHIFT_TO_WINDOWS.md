# Shift to Windows: status, plan and setup

Written 2026-11-05 on branch `dev-basit`. Basit is moving this project from a Mac to a Windows gaming laptop so the two local Qwen models can be run there. Read this top to bottom on the new machine.

## 1. What has been done so far

**Plan and foundations (Basit, earlier)**
- Spec schemas, static validator (V001-V070), generator, DAG baseline and compiler, CRM domain (tools, 25 tasks, manual state machines), `typedflow validate` CLI.
- Sherpa fork `basitkhvn/sherpa` (branch `dev-basit`) with two changes: a fix so state machines no longer share `explicit_transitions`, and a JSON state-machine loader. TypedFlow pins the fork at commit `d51caa2`.

**Raahim (merged to `main` as PR #1)**
- Product domain (tools, 25 tasks, 5 manual state machines), the evaluation oracle, metrics and statistics, tables and failure sampler, the WorfBench (Track A) pipeline.
- Pre-freeze decision: models are local Qwen only (see section 3). No paid APIs.

**Moiz (merged to `main` as PR #2)**
- Ollama adapters with a SQLite cache, the Sherpa runtime (compiler, guarded policy, agent), fault injection and monitor, repair with budgets, the scheduling domain (tools, 25 tasks, manual state machines), a supervised mode and recovery inspector.
- His `PENDING.md` is the full remaining-work checklist. Read it.

**Basit, this session**
- Merged PR #1 and PR #2 into `main`, synced `dev-basit`, fixed one stale test.
- Installed the local Sherpa fork in the venv so the real runtime tests run (479 pass, 1 skipped).
- Added `typedflow/eval/run.py`, the shared resumable grid runner for `g1`, `g2`, `g2x`, `g3`, `abl`. It replays from the cache by default and only calls the model with `--allow-live`.
- Added the `g1` grid and the matched-attempt diagnostic (`typedflow/experiments/gap1.py`, systems G1-U2 and G1-V2).
- Everything is tested with stubs. **No live model has run yet.**

## 2. What we are doing now

Nothing more can be proven until the two models actually run. The order of work:

1. Install and verify the two models on the Windows laptop (section 4 to 6).
2. Smoke test both models, then a small dev pilot (section 7).
3. Dev ceiling check: run G1-A on the dev split with the primary model. If more than 80% of plans are executable, harden the tasks (decoys, longer chains, type traps) and re-check.
4. Check that the prompts fit the 8B model's 4,096-token context.
5. Team decisions listed in `PENDING.md` (F1-F5), then the freeze tag `v1-freeze`.
6. Full runs on the test split: `g1`, `g2`, `g2x`, `g3`, `abl`, plus Track A and `base`. Then analysis, failure labelling, the v2 cycle, the paper (written by students), submission.

Not done and not mine to rush: Sherpa upstream pull requests (optional), `base` runs (R-S, R-L), shared CI workflow, `make reproduce`.

## 3. The two models

| Role | Ollama tag | Size | Used for |
|---|---|---|---|
| Primary (`qwen35`) | `qwen3.5:4b` (Q4_K_M) | about 3 GB | `g1`, `g2`, `g3`, `abl`, ceiling check |
| Secondary (`qwen3`) | `qwen3:8b` (Q4_K_M) | about 5 GB | `g2x` and the second `g1` run |

Both are exact, pinned in `configs/models.yaml` (digests, Ollama version `0.40.4`, temperature 0, seed 4015 plus rep, 1,500 output tokens, context 8,192 for primary and 4,096 for secondary). The code checks the installed model's digest and refuses to run if it does not match, so do not substitute other models. Run one model at a time; concurrency is 1.

## 4. Install the tools on Windows (once)

Use **PowerShell** (the prompt starts with `PS`).

1. **Git**: git-scm.com
2. **Python 3.12**: python.org, tick **Add python.exe to PATH**. Use 3.11, 3.12 or 3.13, not 3.14 (the pinned Sherpa does not support it).
3. **uv**: `pip install uv`
4. **Ollama**: ollama.com. The project pins `0.40.4`; install that if available, otherwise the latest.
5. Close and reopen PowerShell after installing.

If a command is "not found", its folder is not on PATH. Fix with: Start menu, type `environment variables`, **Edit environment variables for your account**, select **Path**, **Edit**, **New**, paste the folder, OK on every window, then open a new PowerShell.

## 5. Get the code

```powershell
git clone https://github.com/muhammad-moiz-ansari/typedflow.git
cd typedflow
git checkout dev-basit
git clone https://github.com/basitkhvn/sherpa.git ..\sherpa
git -C ..\sherpa checkout dev-basit
uv venv --python 3.12 .venv
.venv\Scripts\activate
uv pip install -e ".[dev]"
uv pip install -e ..\sherpa\src
python -m pytest -q
```

Expect about 479 passed and 1 skipped. The Sherpa folder must sit next to the typedflow folder. If tests fail, stop and fix before running models.

If PowerShell blocks `activate`, run once: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.

## 6. Install the two models

```powershell
ollama pull qwen3.5:4b
ollama pull qwen3:8b
ollama list
```

Compare the digests with `configs/models.yaml`. The 4B digest starts `d8b0f5e9`, the 8B starts `500a1f06`. If they differ, do not run experiments; tell the team, because changing a digest changes the experiment. Check Ollama is running with `ollama ps` (the Ollama app in the system tray starts it; the server is at `http://127.0.0.1:11434`).

Memory: speed depends on GPU memory (VRAM), not system RAM. Close games and heavy apps while running. Never load both models at once.

## 7. Use the models

Smoke tests (one minute each):

```powershell
python -m typedflow.llm.smoke --config configs/models.yaml --profile qwen35 --mode json
python -m typedflow.llm.smoke --config configs/models.yaml --profile qwen35 --mode text
python -m typedflow.llm.smoke --config configs/models.yaml --profile qwen3 --mode json
python -m typedflow.llm.smoke --config configs/models.yaml --profile qwen3 --mode text
```

Small dev pilot (one task per domain, one repetition, `g1`):

```powershell
python -m typedflow.eval.run --exp g1 --split dev --limit-tasks 1 --reps 1 --cache results\pilot\qwen35.sqlite --out-dir results\pilot\g1-qwen35 --allow-live --allow-dirty
python -m typedflow.eval.run --exp g1 --model qwen3 --split dev --limit-tasks 1 --reps 1 --cache results\pilot\qwen3.sqlite --out-dir results\pilot\g1-qwen3 --allow-live --allow-dirty
```

Notes on the runner:
- Without `--allow-live` it only replays the cache and never calls the model.
- Results go to `runs.jsonl` and `manifest.json` in the output folder. Re-running the same command resumes and skips finished runs.
- Use a fresh `--out-dir` and its own `--cache` per experiment and per model. Never reuse a cache between models.
- The test split needs the `v1-freeze` tag at HEAD (or `--allow-unfrozen`, not for real runs). Never tune on test tasks.
- `g2x` uses the secondary model; `g2`, `g3`, `abl` use the primary; `g1` runs once per model.

Try one task by hand with the supervised CLI: see `docs/SUPERVISED_DEMO.md`.

## 8. Working rules for the team

- Work on `dev-basit` only; `main` changes through reviewed pull requests.
- Small commits, one concern each, no squashing, no AI attribution lines.
- Update your section of `PROGRESS.md` with each piece of work.
- Never modify `typedflow-baseline/` or Phase 1 results. New runs write to new folders.
- Do not commit `.env` or the SQLite caches of failed experiments; keep stub and live caches separate.

## 9. What to send back after the first runs

The printed smoke-test output, each `manifest.json` from the pilot, and `runs.jsonl`. The first things to look at: does the 8B model's 4,096 context fit the prompts, how long one run takes (needed for the full-grid time estimate), and whether the dev ceiling check says the tasks are too easy or too hard.
