"""Explicit condition identities for Moiz's executable-track integration."""

from dataclasses import asdict, dataclass, field
import hashlib
import json
import math

from typedflow.repair.budget import BudgetLimits
from typedflow.runtime.faults import SCHEDULE_VERSION


def fingerprint(value) -> str:
    """Process-independent canonical JSON identity."""
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                     ensure_ascii=False, allow_nan=False).encode()).hexdigest()


# Gap 1 generation-only systems (CONTEXT 9.6 plus the matched-attempt amendment).
GAP1_SYSTEMS = ("G1-A", "G1-A-dag", "G1-B-dag", "G1-U2", "G1-V2")
DAG_SYSTEMS = {"B0", "G1-A-dag", "G1-B-dag"}
NO_VALIDATION_SYSTEMS = {"B0", "TF-no-validator", "G1-A", "G1-A-dag", "G1-U2", "G1-V2"}
NO_RECOVERY_SYSTEMS = {"B0", "E0", *GAP1_SYSTEMS}


@dataclass(frozen=True)
class Condition:
    """Behavior settings, independent of task/repetition and display labels."""

    exp_id: str
    system: str
    model: str
    fault_rate: float
    budgets: BudgetLimits = field(default_factory=BudgetLimits)
    representation: str = "tfsm"
    static_validation: bool = True
    include_history: bool = True

    def __post_init__(self):
        if self.exp_id not in {"g1", "g2", "g2x", "g3", "abl"}:
            raise ValueError("Adapter supports g1, g2, g2x, g3 and abl only")
        if self.system not in {"B0", "E0", "E1", "E3", "TF", "TF-no-validator", "TF-no-history", *GAP1_SYSTEMS}:
            raise ValueError("Unsupported system adapter")
        if not math.isfinite(self.fault_rate) or not 0 <= self.fault_rate <= 1:
            raise ValueError("Invalid fault rate")
        if self.representation not in ("tfsm", "tfdag"):
            raise ValueError("Unknown representation")
        if self.system == "B0" and (self.representation != "tfdag" or self.static_validation):
            raise ValueError("B0 requires the existing unvalidated DAG generation path")
        if (self.representation == "tfdag") != (self.system in DAG_SYSTEMS):
            raise ValueError("Representation disagrees with system")
        if (not self.static_validation) != (self.system in NO_VALIDATION_SYSTEMS):
            raise ValueError("Static-validation flag disagrees with system")
        if self.exp_id == "g1" and self.system not in {"B0", "E0", *GAP1_SYSTEMS}:
            raise ValueError("g1 contains only generation systems (no recovery)")
        if self.system in GAP1_SYSTEMS and (self.exp_id != "g1" or self.fault_rate != 0 or self.budgets.repair_calls):
            raise ValueError("Gap 1 systems run only in g1, without faults or recovery")
        if (not self.include_history) != (self.system == "TF-no-history"):
            raise ValueError("History flag disagrees with system")

    def effective(self, profile: dict, evidence_kind: str) -> dict:
        """Include every behavior-changing model, budget and ablation setting."""
        return {"system": self.system, "model": self.model, "model_profile": profile,
                "fault_rate": self.fault_rate, "budgets": asdict(self.budgets),
                "representation": self.representation, "static_validation": self.static_validation,
                "include_history": self.include_history, "fault_schedule": SCHEDULE_VERSION,
                "evidence_kind": evidence_kind, "cap_zero_policy": "zero_llm_fixed_recovery_allowed",
                "generation_policy": {"format_repair_calls": 0 if self.system in {"G1-U2", "G1-V2"} else 1,
                                      "regenerations": 1 if self.system in {"G1-U2", "G1-V2"} else int(self.static_validation),
                                      "template": "b0_dag.md" if self.system == "B0" else f"generate_{self.representation}.md"},
                "runtime_schema_enforcement": True, "repair_contract_validation": True, "concurrency": 1}

    def condition_id(self, profile: dict, evidence_kind: str) -> str:
        return self.exp_id + "-" + fingerprint(self.effective(profile, evidence_kind))[:24]


def conditions(exp_id: str, model: str, *, rates=None) -> list[Condition]:
    """Construct dev subsets of the approved system grid, without launching runs."""
    if exp_id in {"g2", "g2x"}:
        rates = (0, 0.25) if rates is None else rates
        result = []
        for rate in rates:
            for system in ("B0", "E0", "E1", "E3", "TF"):
                limits = BudgetLimits(10, 60, 40000) if system == "E3" else BudgetLimits(0 if system in {"B0", "E0"} else 2, 20, 4000)
                result.append(Condition(exp_id, system, model, rate, limits,
                                        "tfdag" if system == "B0" else "tfsm", system != "B0"))
        return result
    if exp_id == "g1":
        none = BudgetLimits(0, 20, 4000)
        specs = [("B0", "tfdag", False), ("G1-A", "tfsm", False), ("G1-A-dag", "tfdag", False),
                 ("G1-B-dag", "tfdag", True), ("E0", "tfsm", True),
                 ("G1-U2", "tfsm", False), ("G1-V2", "tfsm", False)]
        return [Condition(exp_id, system, model, 0, none, rep, validated) for system, rep, validated in specs]
    if exp_id == "g3":
        return [Condition(exp_id, "TF", model, .25, BudgetLimits(cap, 20, 4000)) for cap in (0, 1, 2, 4, 10)]
    if exp_id == "abl":
        return [Condition(exp_id, "TF-no-validator", model, .25, static_validation=False),
                Condition(exp_id, "TF-no-history", model, .25, include_history=False)]
    raise ValueError("Unknown experiment")


def validate_record(row: dict) -> None:
    """Refuse changed budgets/model settings under an existing condition/run ID."""
    expected = row["exp_id"] + "-" + fingerprint(row["condition"])[:24]
    if row["condition_id"] != expected:
        raise ValueError("Condition identity does not match its effective settings")
    for field in ("system", "model", "representation", "fault_rate"):
        if row[field] != row["condition"][field]:
            raise ValueError(f"Row and condition disagree: {field}")
    if fingerprint(row["model_profile"]) != fingerprint(row["condition"]["model_profile"]):
        raise ValueError("Model profile changed within condition")
    if row["cost"]["limits"] != row["condition"]["budgets"]:
        raise ValueError("Budget caps changed within condition")
    run_id = fingerprint([expected, row["task_sha256"], row["rep"], row["provenance"]])[:32]
    if row["run_id"] != run_id:
        raise ValueError("Run identity/provenance mismatch")
    if row["decoding_seed"] != row["model_profile"]["seed_base"] + row["rep"]:
        raise ValueError("Repetition seed mismatch")
    for call in row["llm_calls"]:
        if call["messages_sha256"] != fingerprint(call["messages"]):
            raise ValueError("LLM prompt provenance mismatch")
    for key in ("in_tokens", "out_tokens", "usd", "tool_calls", "repair_calls", "recovery_tokens", "wall_ms", "patch_ops", "recomputed_transitions"):
        value = row["cost"][key]
        if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
            raise ValueError(f"Invalid declared numeric cost: {key}")
