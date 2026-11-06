"""Moiz-owned system boundary for the team's evaluator, not a shared run harness."""

from copy import deepcopy
from dataclasses import asdict
from datetime import datetime, timezone
from time import perf_counter

from typedflow.experiments.conditions import NO_RECOVERY_SYSTEMS, Condition, fingerprint
from typedflow.experiments.gap1 import Gap1Pool
from typedflow.experiments.model_io import CapturedLLM, logical_totals
from typedflow.generator.generator import Generator
from typedflow.repair.controller import RepairController
from typedflow.repair.patch import diff
from typedflow.runtime.agent import run_workflow
from typedflow.runtime.faults import FaultConfig
from typedflow.spec.models import schema_errors
from typedflow.validator import tfsm, tfdag


def safe_task(task):
    """The only task fields that may enter a model prompt."""
    return {key: deepcopy(task[key]) for key in ("objective", "inputs", "allowed_tools", "output_schema")}


class InitialPlanPool:
    """One generation pipeline per identity; share the first call across ablations."""

    def __init__(self, llm, profile, catalog):
        self.llm, self.profile, self.catalog = llm, profile, catalog
        self.responses, self.plans = {}, {}

    def prepare(self, task, condition, rep):
        safe = safe_task(task)
        contracts = [self.catalog.describe(name) for name in safe["allowed_tools"] if name in self.catalog]
        template = "b0_dag.md" if condition.system == "B0" else f"generate_{condition.representation}.md"
        key = fingerprint([safe, contracts, self.profile, rep, template, condition.representation, condition.static_validation])
        if key in self.plans:
            plan = deepcopy(self.plans[key])
            for call in plan["calls"]:
                call.update(cache_hit=True, reuse="shared_initial_plan")
            plan["reused"] = True
            return plan
        capture = CapturedLLM(self.llm, self.profile, memo=self.responses)
        try:
            generated = Generator(capture, catalog=self.catalog, representation=condition.representation,
                                  validate=condition.static_validation,
                                  template="b0_dag.md" if condition.system == "B0" else None).generate(safe, rep)
            spec = generated.spec
            candidates = generated.versions
            parsed_spec = candidates[0]["spec"] if candidates else spec
            parse_valid = parsed_spec is not None and not schema_errors(parsed_spec, condition.representation)
            validator = tfdag if condition.representation == "tfdag" else tfsm
            diagnostic = validator.validate(spec if spec is not None else candidates[-1]["spec"], safe, catalog=self.catalog) if (spec is not None or candidates) else None
            plan = {"status": generated.status, "spec": deepcopy(spec), "versions": deepcopy(candidates),
                    "parse_valid": parse_valid, "contract_valid": bool(diagnostic and diagnostic.valid),
                    "diagnostic": diagnostic.model_dump() if diagnostic else None,
                    "regenerated": generated.regenerated, "error": None}
        except Exception as exc:
            plan = {"status": "provider_error", "spec": None, "versions": [], "parse_valid": False,
                    "contract_valid": False, "diagnostic": None, "regenerated": False, "error": str(exc)}
        plan.update(calls=deepcopy(capture.records), initial_plan_id=key, reused=False)
        # Failed provider calls/offline misses must be retryable, not cached successes.
        if plan["status"] != "provider_error":
            self.plans[key] = deepcopy(plan)
        return plan


class MoizSystems:
    """Execute one condition with an injected team oracle and a single model profile."""

    def __init__(self, llm, profile: dict, model_key: str, catalog, oracle, provenance: dict,
                 *, evidence_kind: str = "stubbed_dev_pilot", controller_factory=RepairController):
        self.llm, self.profile, self.model_key, self.catalog = llm, deepcopy(profile), model_key, catalog
        self.oracle, self.provenance = oracle, deepcopy(provenance)
        self.evidence_kind, self.controller_factory = evidence_kind, controller_factory
        self.initial = InitialPlanPool(llm, self.profile, catalog)
        self.matched = Gap1Pool(llm, self.profile, catalog)

    def behavior(self, condition):
        """Version each condition by actual source provenance as well as settings."""
        return {**condition.effective(self.profile, self.evidence_kind), "source_version": fingerprint(self.provenance)}

    def condition_id(self, condition):
        return condition.exp_id + "-" + fingerprint(self.behavior(condition))[:24]

    def run_condition(self, task: dict, condition: Condition, rep: int = 0) -> dict:
        """Generate/share a plan, execute in Sherpa, then evaluate outside the model."""
        if condition.model != self.model_key or type(rep) is not int or rep < 0:
            raise ValueError("Condition model/repetition does not match this adapter")
        started = perf_counter()
        plan = (self.matched if condition.system in {"G1-U2", "G1-V2"} else self.initial).prepare(task, condition, rep)
        recovery_io = CapturedLLM(self.llm, self.profile)
        timed_trace = []
        def observe(event):
            event.update(ts=datetime.now(timezone.utc).isoformat(), elapsed_ms=(perf_counter() - started) * 1000)
            timed_trace.append(event)
        runtime = None
        if plan["spec"] is not None and plan["status"] == "ok":
            mode = "none" if condition.system in NO_RECOVERY_SYSTEMS else "fixed" if condition.system == "E1" else "model"
            controller = self.controller_factory(recovery_io, mode=mode, include_history=condition.include_history)
            runtime = run_workflow(plan["spec"], task["inputs"], task=safe_task(task), catalog=self.catalog,
                                   fault_config=FaultConfig(task_id=task["task_id"], rate=condition.fault_rate, rep=rep),
                                   recovery_controller=controller, budget_limits=condition.budgets, trace_callback=observe)
        terminal, output = (runtime.terminal, runtime.final_output) if runtime else (None, None)
        final_store = runtime.final_store if runtime else {"tickets": {}, "meetings": {}}
        verdict = self.oracle(task, terminal, output, final_store)
        calls = deepcopy(plan["calls"]) + deepcopy(recovery_io.records)
        totals = logical_totals(calls)
        versions = []
        for version in plan["versions"]:
            item = deepcopy(version)
            item.update(version=len(versions), diff_from_prev=diff(versions[-1]["spec"], item["spec"]) if versions else [])
            versions.append(item)
        # DAG execution versions are TFSMs. Keep those separately from the input DAG.
        runtime_versions = deepcopy(runtime.spec_versions) if runtime else []
        if condition.representation == "tfsm":
            offset = max(0, len(versions) - 1)
            for item in runtime_versions[1:]:
                item["version"] = len(versions)
                versions.append(item)
            for event in timed_trace:
                if "spec_version" in event:
                    event["spec_version"] += offset
        cost = {"usd": 0.0, "tool_calls": 0, "repair_calls": 0, "recovery_tokens": 0,
                "patch_ops": 0, "recomputed_transitions": 0, **(runtime.cost if runtime else {}),
                **totals, "llm_calls": len(calls), "wall_ms": (perf_counter() - started) * 1000}
        cost["limits"] = asdict(condition.budgets)
        behavior = self.behavior(condition)
        condition_id = self.condition_id(condition)
        run_id = fingerprint([condition_id, fingerprint(task), rep, self.provenance])[:32]
        runtime_valid = runtime.experiment_valid if runtime else True
        return {
            "run_id": run_id, "condition_id": condition_id, "condition": behavior,
            "reuse_signature": fingerprint([behavior, fingerprint(task), rep, self.provenance]),
            "exp_id": condition.exp_id, "system": condition.system, "model": condition.model,
            "model_profile": deepcopy(self.profile), "representation": condition.representation,
            "task_id": task["task_id"], "domain": task["domain"], "split": task["split"],
            "feasible": task["feasible"], "difficulty": task["difficulty"], "requires_branch": task["requires_branch"],
            "rep": rep, "seed": 4015, "fault_rate": condition.fault_rate, "evidence_kind": self.evidence_kind,
            "decoding_seed": self.profile["seed_base"] + rep,
            "git_sha": self.provenance.get("git_sha"), "sherpa_sha": self.provenance.get("sherpa_sha"),
            "provenance": deepcopy(self.provenance), "catalog_revision": 1,
            "task_sha256": fingerprint(task), "initial_plan_id": plan["initial_plan_id"],
            "first_attempt_id": fingerprint([self.profile, rep, next((call["messages_sha256"] for call in calls if call["purpose"] == "generate"), None)]),
            "generation": {key: plan[key] for key in ("status", "parse_valid", "contract_valid", "regenerated", "reused", "error")},
            "generation_validation": plan["diagnostic"],
            "prompt_sha256": {purpose: next((call["messages_sha256"] for call in calls if call["purpose"] == purpose), None)
                              for purpose in ("generate", "format_repair", "regenerate", "repair", "replan")},
            "llm_calls": calls, "spec_versions": versions, "runtime_spec_versions": runtime_versions,
            "trace": timed_trace, "failures": [f.to_dict() for f in runtime.failures] if runtime else [],
            "recovery_decisions": deepcopy(runtime.recovery_decisions) if runtime else [],
            "outcome": {"terminal": terminal, "final_output": output, "oracle_pass": verdict.passed,
                        "oracle_errors": list(verdict.errors), "abstained": terminal == "abstained",
                        "runtime_failure": runtime.runtime_failure if runtime else False,
                        "executed": runtime is not None, "end_reason": runtime.end_reason if runtime else plan["status"]},
            "final_store": deepcopy(final_store), "faults_realised": deepcopy(runtime.faults_realised) if runtime else [],
            "faults_rejected": deepcopy(runtime.faults_rejected) if runtime else [],
            "recoverable": runtime.recoverable if runtime else None, "cost": cost,
            "experiment_valid": runtime_valid and totals["usage_complete"] and plan["status"] != "provider_error",
        }
