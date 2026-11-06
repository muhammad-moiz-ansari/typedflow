# Handoff to Raahim (2026-11-06, from Basit's `dev-basit`)

Everything below is on `main` and `dev-basit`. Pull, then run `uv pip install -e ".[dev,sherpa,inspector]"`
(see `SHIFT_TO_WINDOWS.md` for the full laptop setup and the pinned Sherpa fork `basitkhvn/sherpa@679f4fa`).
Tests: 600+ pass, none skipped. Nothing here is frozen: no tag, no `v1-freeze`, no test-split run.

## What Basit did

- Set the project up on a Windows laptop with both pinned models (4B primary, 8B secondary).
- Fixed the Sherpa import-time NLTK download (S1) in the fork, added audit/prompt-size/CI/upload/write-safety tooling.
- Ran small live **dev** pilots (1 task per domain, 1 rep) for g1/g2/g3/abl/g2x. See `results/pilot/README.md`.
- Found that first-attempt `tfsm` plans fail static validation, so fault/recovery experiments produced no data.
- Changed prompts and retry hints **on dev only** (commits `438998c`, `4cc7c03`, `7c2d718`). Wording and one example only;
  the validator accepts and rejects exactly the same plans as before.

## Result of the prompt/hint work (4B model, g1, 3 dev tasks, so only an early sign)

| Format, with validation | Before | After |
| --- | --- | --- |
| `tfdag` (`G1-B-dag`) oracle pass | 2 of 3 | 3 of 3 |
| `tfsm` (`G1-V2`) oracle pass | 0 of 3 | 1 of 3 |

All format errors (V001) disappeared. What remains are plan-logic errors (below). Runs: `results/pilot/g1-qwen35-hints{,3,4}`
(`hints` = first hints, `hints3` = + null-action hint, `hints4` = + matching-output hint and action-less example).
`hints2` was stopped by the temperature guard and is not committed.

## Assigned to Raahim (in this order)

1. **Targeted hints for the remaining `tfsm` logic errors (dev only).** Seen in `hints4`:
   - V022 / V031: a state with no way forward or no path to a terminal state.
   - V033: an unguarded transition placed before later transitions of the same state.
   - V045 / V046 / V050 / V060: a value used on a path where it is not set; the final output not set on every path.
   - V047: a field that is not in the tool's declared output.
   Put the fixes in `typedflow/validator/hints.py` (hint text only, see `tests/test_validator_hints.py`) and, if needed,
   `typedflow/generator/prompts/` and `typedflow/generator/examples.py`. Do not change what the validator accepts.
   Re-run the small g1 pilot (command below) and record the folder.
2. **Full dev run, 5 tasks per domain (105 rows for g1 on the primary model)** with the improved prompts. Basit's attempt was
   stopped at 27 rows by memory pressure (close other programs, watch RAM). This gives a real number instead of 3 tasks.
3. **Re-run the small g2, g3, abl and g2x pilots** with the new prompts and check whether faults and recovery are now
   exercised (rows with realised faults and recovery decisions). Their current folders used the old prompts and are stale.
   This unlocks D1, D2 (duration estimate), L6 and L8.
4. **Decide the secondary model's 4,096 context (L4).** No overflow so far (largest prompt 3,230 tokens) but thin headroom;
   run `python -m typedflow.experiments.prompt_budget --split dev` after any prompt change (the new text is a little longer).
5. **Bring F1-F5 to the team** (unsupported drift, schedule semantics, cap-zero meaning, G3 cap-10 reuse, final fault rates),
   then F6 freeze. Those are the blockers for the full experiments (E1-E6).

Rule: any prompt, hint or example change made after looking at dev results is a **dev-informed change**. List it in
`PROGRESS.md`, retest on dev, and record the final prompt hashes at the freeze (F6). Never tune on the test split.

## Commands

```bash
# small pilot (1 task per domain, 1 rep), under the temperature guard
PY="$(pwd -W)/.venv/Scripts/python.exe"
"$PY" tools/gpu_guard.py --start-max 58 --kill-at 83 -- "$PY" -m typedflow.eval.run --exp g1 --split dev \
  --limit-tasks 1 --reps 1 --cache results/pilot/NAME.sqlite --out-dir results/pilot/NAME --allow-live --allow-dirty
python -m typedflow.eval.audit results/pilot/NAME/runs.jsonl      # record-contract audit, must report 0 errors
python -m typedflow.experiments.prompt_budget --split dev         # prompt size vs context
# full dev set for one experiment: drop --limit-tasks 1 (still --reps 1)
```

Use absolute Windows paths for the guard's child command. Use a fresh `--out-dir` each time; never overwrite old evidence.

## Hardware notes (RTX 3070 Laptop, 8 GB)

- A run takes the GPU to roughly 75-81 C. `tools/gpu_guard.py` waits until the GPU is at or below `--start-max`, kills the run at
  `--kill-at` and unloads the models. Exit 90 means it overheated (let it cool, then rerun with the same cache; finished calls are cached).
- The GPU runs hotter back to back. Raise the laptop, or leave a few minutes between runs.
- Each fresh model call takes about 14 s, including reload (`keep_alive: 0`).
- Ollama must run with `OLLAMA_MODELS` pointing at the models folder. If the tray app starts its own server without it, `ollama list` is empty:
  quit the tray app and start `ollama serve` from a shell where the variable is set.
- Do not kill `ollama.exe` to free memory; use `ollama stop <model>`.

## Open caveats

- CI (`.github/workflows/tests.yml`) is written but has not run on GitHub yet (R1).
- Real-browser/responsive checks (U2) and the diagram presentation acceptance (U3) are still open.
- Analysis, human failure labels, v2 cycle, paper, viva and demo packaging (A1-A7) wait for frozen results.
