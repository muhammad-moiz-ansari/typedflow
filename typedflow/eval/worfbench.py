"""Frozen Track A inputs and S0/S1 generation using official prompt construction."""
from __future__ import annotations

import ast
from copy import deepcopy
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import runpy
import subprocess
import sys

from typedflow.generator.llm_protocol import LLM
from typedflow.validator.worfbench import tool_names, validate

UPSTREAM_SHA = "38a6455557128dffceae9a08ffd745f04a4a9d03"


def verify_upstream(repo: Path) -> None:
    sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip()
    dirty = subprocess.check_output(["git", "status", "--porcelain", "--untracked-files=no"],
                                    cwd=repo, text=True).strip()
    if sha != UPSTREAM_SHA or dirty:
        raise ValueError("WorfBench checkout must be clean and at the frozen revision")


def load_frozen(directory: Path) -> list[dict]:
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    content = (directory / manifest["task_file"]).read_bytes()
    if (manifest["upstream_revision"] != UPSTREAM_SHA
            or hashlib.sha256(content).hexdigest() != manifest["task_file_sha256"]):
        raise ValueError("frozen WorfBench provenance or task checksum differs")
    tasks = [json.loads(line) for line in content.decode("utf-8").splitlines()]
    if len(tasks) != 200 or len({t["id"] for t in tasks}) != 200:
        raise ValueError("expected 200 distinct frozen tasks")
    return tasks


def official_messages(task: dict, repo: Path, *, few_shot: bool = True) -> list[dict]:
    """Run the pinned upstream build_message function, without importing its CLI.

    Importing node_eval imports the embedding stack even for prompt construction.
    Selecting this unchanged AST function avoids that unnecessary dependency.
    The synthetic final assistant message supplies the slot build_message excludes;
    the reference answer is never supplied to the generator.
    """
    verify_upstream(repo)
    tree = ast.parse((repo / "node_eval.py").read_text(encoding="utf-8"))
    function = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "build_message")
    examples = runpy.run_path(str(repo / "prompts/eval_prompt.py"))["two_shot_example"]
    namespace = {"example": examples}
    exec(compile(ast.Module(body=[function], type_ignores=[]), "official_build_message", "exec"), namespace)
    query = deepcopy(task["input_messages"]) + [{"role": "assistant", "content": ""}]
    return namespace["build_message"](query, few_shot, task["source"])


def generate(task: dict, llm: LLM, repo: Path, *, system: str, rep: int = 0) -> dict:
    """One S0 call, or S1 plus at most one structurally guided regeneration.

    Textual graph output must not use provider-enforced JSON mode. Persist this
    record through the calling experiment runner/cache; this function does no IO.
    """
    if system not in {"S0", "S1"}:
        raise ValueError("Track A system must be S0 or S1")
    messages = official_messages(task, repo)
    prompt_hash = hashlib.sha256(json.dumps(messages, sort_keys=True).encode()).hexdigest()
    allowed = tool_names(task) if task["family"] == "function_calling" else None
    first = llm.complete(messages, purpose="generate", rep=rep)
    issues = validate(first.text, allowed_tools=allowed)
    attempts = [{"purpose": "generate", **asdict(first), "issues": [asdict(i) for i in issues]}]
    final = first.text
    if system == "S1" and issues:
        feedback = "Correct the workflow using these structural checks; retain the Node/Edges format:\n"
        feedback += "\n".join(f"{i.code}: {i.message}" for i in issues[:15])
        second = llm.complete(messages + [{"role": "assistant", "content": first.text},
                                         {"role": "user", "content": feedback}],
                              purpose="regenerate", rep=rep)
        final = second.text
        attempts.append({"purpose": "regenerate", **asdict(second),
                         "issues": [asdict(i) for i in validate(final, allowed_tools=allowed)]})
    return {"task_id": task["id"], "family": task["family"], "source": task["source"],
            "system": system, "rep": rep, "upstream_sha": UPSTREAM_SHA,
            "prompt_sha256": prompt_hash, "few_shot": True,
            "workflow": final, "attempts": attempts,
            "regenerated": len(attempts) > 1,
            "structurally_valid": not attempts[-1]["issues"],
            "in_tokens": sum(a["in_tokens"] for a in attempts),
            "out_tokens": sum(a["out_tokens"] for a in attempts),
            "latency_ms": sum(a["latency_ms"] for a in attempts)}


def export_official_inputs(tasks: list[dict], runs: list[dict], directory: Path) -> None:
    """Export aligned gold/pred arrays for the unmodified official CLI, one condition.

    Accepts one repetition/system only; incomplete or mixed conditions fail loudly.
    Reference answers enter scoring files only, never generation prompts.
    """
    if not runs or len({(r["system"], r["rep"]) for r in runs}) != 1:
        raise ValueError("export exactly one system/repetition condition")
    by_id = {r["task_id"]: r for r in runs}
    if len(by_id) != len(runs) or set(by_id) != {t["id"] for t in tasks}:
        raise ValueError("scoring requires exactly one prediction per supplied task")
    gold = [{"conversations": deepcopy(t["input_messages"]) + [
        {"role": "assistant", "content": t["reference_workflow"]}]} for t in tasks]
    pred = [{"workflow": by_id[t["id"]]["workflow"]} for t in tasks]
    directory.mkdir(parents=True, exist_ok=True)
    for name, data in (("gold.json", gold), ("pred.json", pred)):
        (directory / name).write_text(json.dumps(data, indent=2), encoding="utf-8")


def score_official(repo: Path, directory: Path, *, model: str = "all-mpnet-base-v2",
                   python: str = sys.executable) -> dict:
    """Run upstream CLI unchanged in its provisioned Python environment.

    Requires the official evaluator's embedding dependencies and model. Does not
    install or download them itself. Upstream failures propagate, never become
    invented zero scores. Node/graph labels remain upstream's labels.
    """
    verify_upstream(repo)
    repo, directory = repo.resolve(), directory.resolve()
    if not (directory / "gold.json").is_file() or not (directory / "pred.json").is_file():
        raise ValueError("export official gold/pred inputs before scoring")
    scores = {}
    for mode in ("node", "graph"):
        output = directory / f"official_{mode}.json"
        subprocess.run([python, str(repo / "node_eval.py"), "--task", "eval_workflow",
                        "--gold_path", str(directory / "gold.json"),
                        "--pred_path", str(directory / "pred.json"),
                        "--eval_model", model, "--eval_type", mode,
                        "--eval_output", str(output)], cwd=repo, check=True)
        scores[mode] = json.loads(output.read_text(encoding="utf-8"))
    record = {"upstream_sha": UPSTREAM_SHA, "matching_model": model,
              "matching_threshold": 0.6, "scores": scores,
              "input_sha256": {name: hashlib.sha256((directory / name).read_bytes()).hexdigest()
                               for name in ("gold.json", "pred.json")}}
    (directory / "scoring_provenance.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
    return record
