"""Small real-model feasibility batch with raw prompts and execution oracles.

Uses native Ollama or Gemini REST APIs, never executes generated Python, and
restricts execution to four local read-only tools. No third-party dependencies.
"""

from __future__ import annotations

import argparse
from dataclasses import asdict
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
from statistics import mean
import sys
from time import perf_counter
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from typedflow.executor import WorkflowExecutor
from typedflow.model import Workflow
from typedflow.tools import CATALOG, default_registry
from typedflow.validator import WorkflowValidator


SYSTEM = """You generate executable workflows, not answers. Return ONE JSON object
with keys id, objective, nodes, output_node. nodes is an array of objects containing
id, tool, args (an object), and depends_on (an array of node IDs).
Only use the listed tools. All task data must come from tool calls; do not invent
product data. Pass an upstream list using the string $node_id.items, never an
object or a natural-language description. Every referenced upstream node must
also appear in depends_on. Dependencies must form an acyclic graph. The output
node must call summarize. Include every filter and ranking requested by the task.
search_catalog returns {items: [...], count: integer}; filter_min_ram and
rank_items also return {items: [...]}. summarize returns {summary: string,
count: integer}. Output JSON only, no Markdown."""

TOOL_DESCRIPTIONS = [
    {"name": "search_catalog", "args": {"category": "string, use laptop", "max_price": "integer in PKR"}, "returns": {"items": "product array", "count": "integer"}},
    {"name": "filter_min_ram", "args": {"items": "reference to upstream items array", "min_ram_gb": "integer"}, "returns": {"items": "product array", "count": "integer"}},
    {"name": "rank_items", "args": {"items": "reference to upstream items array", "key": "price or rating or ram_gb"}, "description": "price sorts ascending; rating and ram_gb sort descending", "returns": {"items": "product array"}},
    {"name": "summarize", "args": {"items": "reference to upstream items array", "limit": "integer maximum products"}, "returns": {"summary": "formatted string", "count": "integer"}},
]


def load_local_environment():
    """Read only provider settings; never execute or print the file contents."""
    path = ROOT / ".env"
    if not path.is_file():
        return
    allowed = {"GEMINI_API_KEY", "GOOGLE_API_KEY", "GEMINI_MODEL"}
    for raw in path.read_text(encoding="utf-8-sig").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        key, separator, value = line.partition("=")
        key, value = key.strip(), value.strip()
        if separator and key in allowed:
            if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
                value = value[1:-1]
            if value and not os.environ.get(key):
                os.environ[key] = value


def call_json(url, payload=None, headers=None):
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode() if payload is not None else None,
        headers={"Content-Type": "application/json", **(headers or {})},
    )
    try:
        with urllib.request.urlopen(req, timeout=180) as response:
            return json.load(response)
    except urllib.error.HTTPError as exc:
        # Do not echo request headers or credentials.
        raise RuntimeError(f"Provider returned HTTP {exc.code}") from None


class Provider:
    def __init__(self, name, model, endpoint, seed):
        self.name, self.model, self.endpoint, self.seed = name, model, endpoint, seed
        self.key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
        if name == "gemini" and not self.key:
            raise RuntimeError("Set GEMINI_API_KEY locally before selecting Gemini")

    def metadata(self):
        if self.name == "ollama":
            return {"version": call_json(self.endpoint + "/api/version"), "models": call_json(self.endpoint + "/api/tags")}
        return {"provider": "Gemini REST", "model": self.model}

    def generate(self, messages):
        start = perf_counter()
        if self.name == "ollama":
            payload = {"model": self.model, "messages": messages, "stream": False,
                       "format": "json", "keep_alive": "5m",
                       "options": {"temperature": 0, "seed": self.seed, "num_predict": 1000, "num_ctx": 4096}}
            response = call_json(self.endpoint + "/api/chat", payload)
            content = response.get("message", {}).get("content", "")
            tokens = {"input": response.get("prompt_eval_count"), "output": response.get("eval_count")}
        else:
            system = "\n".join(m["content"] for m in messages if m["role"] == "system")
            contents = [{"role": "model" if m["role"] == "assistant" else "user",
                         "parts": [{"text": m["content"]}]} for m in messages if m["role"] != "system"]
            payload = {"systemInstruction": {"parts": [{"text": system}]}, "contents": contents,
                       "generationConfig": {"temperature": 0, "maxOutputTokens": 1500, "responseMimeType": "application/json"}}
            model = self.model.removeprefix("models/")
            response = call_json(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                                 payload, {"x-goog-api-key": self.key})
            candidates = response.get("candidates", [])
            content = "".join(p.get("text", "") for p in candidates[0].get("content", {}).get("parts", [])) if candidates else ""
            usage = response.get("usageMetadata", {})
            tokens = {"input": usage.get("promptTokenCount"), "output": usage.get("candidatesTokenCount")}
        return {"request": payload, "response": response, "text": content,
                "tokens": tokens, "latency_seconds": perf_counter() - start}


def expected_output(names):
    by_name = {p["name"]: p for p in CATALOG}
    chosen = [by_name[n] for n in names]
    return {"summary": "; ".join(f"{p['name']} (PKR {p['price']}, {p['ram_gb']} GB RAM, rating {p['rating']})" for p in chosen),
            "count": len(chosen)}


def assess(text, registry, expected):
    result = {"parse_valid": False, "structural_valid": False,
              "execution_completed": False, "task_success": False}
    try:
        raw = json.loads(text)
        result["parse_valid"] = True
        workflow = Workflow.from_dict(raw)
        issues = WorkflowValidator(registry).validate(workflow)
        result["validation_issues"] = [asdict(i) for i in issues]
        result["structural_valid"] = not issues
        if issues:
            return result
        execution = WorkflowExecutor(registry, enable_repair=False).execute(workflow)
        result["execution"] = asdict(execution)
        result["execution_completed"] = execution.success
        result["task_success"] = execution.success and execution.output == expected
    except Exception as exc:
        result["error"] = f"{type(exc).__name__}: {exc}"
    return result


def summary(cases, which):
    selected = [c["attempts"][0 if which == "initial" else -1] for c in cases if c["attempts"]]
    n = len(cases)
    metrics = {"tasks": n}
    for k in ["parse_valid", "structural_valid", "execution_completed", "task_success"]:
        metrics[k + "_count"] = sum(a["assessment"][k] for a in selected)
        metrics[k + "_rate"] = metrics[k + "_count"] / n if n else 0
    return metrics


def main():
    load_local_environment()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--provider", choices=["ollama", "gemini"], default="ollama")
    parser.add_argument("--model", default=None)
    parser.add_argument("--endpoint", default="http://127.0.0.1:11434")
    parser.add_argument("--seed", type=int, default=4015)
    parser.add_argument("--limit", type=int, default=5)
    parser.add_argument("--output", default=None)
    args = parser.parse_args()
    if args.provider == "gemini" and not args.model:
        args.model = os.environ.get("GEMINI_MODEL") or "gemini-3.5-flash-lite"
    if args.provider == "gemini" and not args.model:
        parser.error("--model must be an available Gemini model identifier")
    model = args.model or "llama3.2:1b"
    endpoint = args.endpoint.rstrip("/")
    if args.provider == "ollama" and endpoint not in {"http://127.0.0.1:11434", "http://localhost:11434"}:
        parser.error("This runner permits only the local Ollama endpoint")
    provider = Provider(args.provider, model, endpoint, args.seed)
    all_tools = default_registry()
    registry = {t["name"]: all_tools[t["name"]] for t in TOOL_DESCRIPTIONS}
    tasks_path = ROOT / "data" / "live_tasks.json"
    tasks = json.loads(tasks_path.read_text(encoding="utf-8"))[:args.limit]
    if not tasks:
        parser.error("At least one task must be selected")
    output = Path(args.output) if args.output else ROOT / "results" / f"live_{args.provider}.json"
    if not output.is_absolute():
        output = ROOT / output
    output.parent.mkdir(parents=True, exist_ok=True)
    if output.exists():
        parser.error("Output already exists; choose a new --output to preserve evidence")
    run = {"started_at": datetime.now(timezone.utc).isoformat(), "provider": args.provider,
           "model": model, "provider_metadata": provider.metadata(),
           "temperature": 0, "seed": args.seed if args.provider == "ollama" else None,
           "structured_output_mode": "JSON object; no full graph schema constraint",
           "dataset_sha256": sha256(tasks_path.read_bytes()).hexdigest(),
           "dataset_path": "data/live_tasks.json", "tool_catalog": TOOL_DESCRIPTIONS,
           "system_prompt": SYSTEM, "cases": [],
           "limits": {"maximum_attempts_per_task": 2, "repair": "one regeneration after structural or execution failure"},
           "limitations": ["Five author-designed development tasks in one synthetic domain", "Single small model and one seed",
                           "Structural validator is not a complete type checker", "JSON mode influences parse validity",
                           "No WorfBench evaluation, fault injection, or scientific runtime-repair comparison"]}
    for task in tasks:
        print(f"Generating {task['id']} with {model}", flush=True)
        expected = expected_output(task["expected_names"])
        messages = [{"role": "system", "content": SYSTEM},
                    {"role": "user", "content": json.dumps({"objective": task["objective"], "tools": TOOL_DESCRIPTIONS})}]
        case = {"task_id": task["id"], "objective": task["objective"], "expected_output": expected, "attempts": []}
        for attempt_index in range(2):
            try:
                generated = provider.generate(messages)
                assessment = assess(generated["text"], registry, expected)
                case["attempts"].append({"number": attempt_index + 1, "generation": generated, "assessment": assessment})
                print(f"  attempt={attempt_index+1} valid={assessment['structural_valid']} completed={assessment['execution_completed']} correct={assessment['task_success']}", flush=True)
            except Exception as exc:
                case["provider_error"] = type(exc).__name__ + ": " + str(exc)
                break
            if assessment["execution_completed"] or attempt_index == 1:
                break
            feedback = {"validation_issues": assessment.get("validation_issues", []), "error": assessment.get("error")}
            if "execution" in assessment:
                feedback["execution_failure"] = assessment["execution"].get("output")
            messages += [{"role": "assistant", "content": generated["text"]},
                         {"role": "user", "content": "Correct this workflow using the errors below. Return the complete corrected JSON graph. Do not change the objective. " + json.dumps(feedback)}]
        run["cases"].append(case)
        # Persist partial evidence after every task so interrupted runs remain useful.
        output.write_text(json.dumps(run, indent=2), encoding="utf-8")
    run["finished_at"] = datetime.now(timezone.utc).isoformat()
    run["initial_metrics"] = summary(run["cases"], "initial")
    run["final_metrics"] = summary(run["cases"], "final")
    attempts = [a for c in run["cases"] for a in c["attempts"]]
    run["usage"] = {"model_calls": len(attempts),
                    "input_tokens": sum(a["generation"]["tokens"]["input"] or 0 for a in attempts),
                    "output_tokens": sum(a["generation"]["tokens"]["output"] or 0 for a in attempts),
                    "model_latency_seconds": sum(a["generation"]["latency_seconds"] for a in attempts),
                    "mean_model_latency_seconds": mean(a["generation"]["latency_seconds"] for a in attempts) if attempts else None,
                    "api_cost_usd": 0 if args.provider == "ollama" else None,
                    "cost_note": "Local electricity and hardware cost not measured" if args.provider == "ollama" else "Apply provider prices for the exact model; cost not yet calculated"}
    output.write_text(json.dumps(run, indent=2), encoding="utf-8")
    print(json.dumps({"initial":run["initial_metrics"], "after_at_most_one_regeneration":run["final_metrics"], "usage":run["usage"]}, indent=2))
    print(f"Saved raw evidence to {output}")


if __name__ == "__main__":
    main()
