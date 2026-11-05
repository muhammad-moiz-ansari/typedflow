"""Single-workflow CLI execution with injectable model and approval boundaries."""

from copy import deepcopy
from dataclasses import asdict
from datetime import datetime, timezone
import json
from pathlib import Path
from time import perf_counter
from unittest.mock import patch
from uuid import uuid4

from jsonschema import Draft202012Validator, SchemaError

from typedflow.catalog import load_domains
from typedflow.experiments.conditions import fingerprint
from typedflow.experiments.model_io import CapturedLLM, logical_totals
from typedflow.generator.generator import Generator
from typedflow.inspection import mermaid, print_record
from typedflow.repair.budget import BudgetLimits
from typedflow.repair.controller import RepairController
from typedflow.repair.patch import diff
from typedflow.runtime.faults import FaultConfig
from typedflow.validator import tfdag, tfsm


class InteractiveProvider:
    """Use a separate request namespace from experimental/stub cache entries."""

    def __init__(self, adapter):
        self.adapter, self.profile, self.calls = adapter, adapter.profile, adapter.calls

    def complete(self, messages, purpose, rep=0):
        return self.adapter.complete(messages, purpose, rep, cache_scope="interactive-live-v1")


def console_approval(payload):
    """Only an explicit yes approves; EOF/interruption fail closed in the runtime."""
    print("Validated recovery proposal: " + json.dumps(payload, indent=2, ensure_ascii=False))
    print(mermaid(payload["candidate"]))
    return input("Apply this recovery change? [y/N] ").strip().lower() in {"y", "yes"}


def execute(task, *, spec=None, llm=None, profile=None, catalog=None, supervised=False,
            approval_callback=None, mode="model", fault_config=None, limits=None, rep=0,
            on_trace=None):
    """Generate/validate then run; never consume oracle/task solution fields."""
    if supervised and approval_callback is None:
        raise ValueError("Supervised execution requires an explicit approval callback")
    if mode not in {"none", "fixed", "model"}:
        raise ValueError("Unknown recovery mode")
    if type(rep) is not int or rep < 0:
        raise ValueError("Repetition must be a nonnegative integer")
    safe = {key: deepcopy(task[key]) for key in ("objective", "inputs", "allowed_tools", "output_schema")}
    if not isinstance(safe["objective"], str) or not safe["objective"].strip() or not isinstance(safe["inputs"], dict):
        raise ValueError("Expected an objective and an inputs object")
    if not isinstance(safe["allowed_tools"], list) or any(not isinstance(t, str) for t in safe["allowed_tools"]):
        raise ValueError("allowed_tools must be a list of tool names")
    try:
        Draft202012Validator.check_schema(safe["output_schema"])
    except SchemaError as exc:
        raise ValueError("Invalid output schema: " + exc.message) from exc
    catalog = catalog or load_domains()
    if any(tool not in catalog for tool in safe["allowed_tools"]):
        raise ValueError("Task contains unknown tools")
    identity = profile or {"model": "injected_stub", "digest": "unspecified"}
    capture = CapturedLLM(llm, identity) if llm is not None else None
    if (spec is None or mode == "model") and capture is None:
        raise ValueError("Generation/model recovery needs a configured provider; use --spec with --recovery fixed/none offline")
    began = perf_counter()
    versions, status, error = [], "ok", None
    try:
        if spec is None:
            generated = Generator(capture, catalog=catalog).generate(safe, rep)
            versions, spec, status = deepcopy(generated.versions), generated.spec, generated.status
        else:
            validator = tfdag if spec.get("spec_version") == "tfdag/1" else tfsm
            report = validator.validate(spec, safe, catalog=catalog).model_dump()
            versions = [{"version": 0, "spec": deepcopy(spec), "created_by": "provided", "validation_report": report}]
            if not report["valid"]:
                status = "invalid_plan"
    except Exception as exc:
        status, error = "generation_error", str(exc)
    timed_trace, result = [], None
    def observe(event):
        event.update(ts=datetime.now(timezone.utc).isoformat(), elapsed_ms=(perf_counter() - began) * 1000)
        timed_trace.append(event)
        if on_trace:
            on_trace(deepcopy(event))
    if status == "ok" and spec is not None:
        # Citation validation is unused here; suppress only Sherpa's eager NLTK fetch.
        with patch("nltk.download", return_value=False):
            from typedflow.runtime.agent import run_workflow
        controller = RepairController(capture, mode=mode,
                                      approval_callback=approval_callback if supervised else None)
        result = run_workflow(spec, safe["inputs"], task=safe, catalog=catalog,
                              recovery_controller=controller, budget_limits=limits or BudgetLimits(),
                              fault_config=fault_config or FaultConfig(rep=rep), trace_callback=observe)
    for index, version in enumerate(versions):
        version.update(version=index, diff_from_prev=diff(versions[index-1]["spec"], version["spec"]) if index else [])
    runtime_versions = deepcopy(result.spec_versions) if result else []
    offset = max(0, len(versions) - 1)
    if spec and spec.get("spec_version") == "tfdag/1":
        pass  # Original DAG and executable TFSM versions remain separately labelled.
    else:
        for version in runtime_versions[1:]:
            version["version"] = len(versions)
            versions.append(version)
        for event in timed_trace:
            if "spec_version" in event:
                event["spec_version"] += offset
    calls = deepcopy(capture.records) if capture else []
    totals = logical_totals(calls)
    return {"record_version": 1, "run_id": "interactive-" + uuid4().hex,
            "evidence_kind": "interactive_run", "supervised": supervised,
            "task": safe, "task_sha256": fingerprint(safe), "model_profile": identity if capture else None,
            "generation_status": status, "generation_error": error,
            "spec_versions": versions, "runtime_spec_versions": runtime_versions, "trace": timed_trace,
            "failures": [f.to_dict() for f in result.failures] if result else [],
            "recovery_decisions": deepcopy(result.recovery_decisions) if result else [],
            "llm_calls": calls, "faults_realised": deepcopy(result.faults_realised) if result else [],
            "faults_rejected": deepcopy(result.faults_rejected) if result else [],
            "fault_config": result.fault_config if result else None,
            "cost": {"usd": 0.0, **(result.cost if result else {}), **totals, "llm_calls": len(calls),
                     "limits": asdict(limits or BudgetLimits()), "wall_ms": (perf_counter()-began)*1000},
            "outcome": {"terminal": result.terminal if result else "abstained",
                        "final_output": result.final_output if result else None,
                        "end_reason": result.end_reason if result else status,
                        "runtime_failure": result.runtime_failure if result else True},
            "final_store": deepcopy(result.final_store) if result else None}


def cmd_run(args):
    """CLI wiring: live provider access requires a deliberate flag; offline is default."""
    from typedflow.llm.cache import SQLiteCache
    from typedflow.llm.ollama import OllamaAdapter
    from typedflow.llm.profiles import load_profile
    if not args.task and (not args.objective or args.output_schema is None or args.allowed_tools is None):
        raise ValueError("Supply --task or --objective, --inputs, --allowed-tools and --output-schema")
    task = json.loads(Path(args.task).read_text(encoding="utf-8-sig")) if args.task else {
        "objective": args.objective, "inputs": json.loads(args.inputs),
        "allowed_tools": args.allowed_tools, "output_schema": json.loads(args.output_schema)}
    if not isinstance(task, dict):
        raise ValueError("Task file must contain an object")
    catalog = load_domains(("common", args.domain))
    spec = json.loads(Path(args.spec).read_text(encoding="utf-8-sig")) if args.spec else None
    if args.spec and not isinstance(spec, dict):
        raise ValueError("Spec file must contain an object")
    llm, profile = None, None
    if args.out and Path(args.out).exists():
        raise ValueError("Output already exists; choose a fresh --out path")
    if args.model:
        if not args.models:
            raise ValueError("--model requires the pinned --models configuration")
        profile = load_profile(args.models, args.model)
        Path(args.cache).parent.mkdir(parents=True, exist_ok=True)
        cache = SQLiteCache(args.cache)
        llm = InteractiveProvider(OllamaAdapter(profile, cache=cache, offline=not args.allow_live))
    if args.allow_live and not args.model:
        raise ValueError("--allow-live requires --model")
    config = FaultConfig(task_id=task.get("task_id", fingerprint(task)), rate=args.fault_rate, rep=args.rep)
    record = execute(task, spec=spec, llm=llm, profile=profile.model_dump() if profile else None,
                     catalog=catalog, supervised=args.supervised, approval_callback=console_approval,
                     mode=args.recovery, fault_config=config, rep=args.rep,
                     on_trace=lambda event: print("Live trace: " + json.dumps(event, ensure_ascii=False)))
    print_record(record, show=args.show)
    if args.out:
        path = Path(args.out)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("x", encoding="utf-8") as handle:
            handle.write(json.dumps(record, indent=2, ensure_ascii=False, allow_nan=False) + "\n")
    return 0 if record["outcome"]["terminal"] == "success" else 1
