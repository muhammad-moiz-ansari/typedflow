"""Run-local, paired SHA-256 fault schedules and deterministic tool faults."""

from __future__ import annotations

from collections import Counter
from copy import deepcopy
from dataclasses import asdict, dataclass
import hashlib
import json
import math
from typing import Any

from jsonschema import Draft202012Validator

from typedflow.catalog.errors import ToolError, ToolTimeout, ToolUnavailable
from typedflow.catalog.registry import Catalog, apply_drift
from typedflow.runtime.errors import RuntimeFailure

CLASSES = ("timeout", "malformed_output", "schema_drift", "unavailable", "persistent_error")
PERSISTENT = frozenset(CLASSES[2:])
SCHEDULE_VERSION = "sha256-json-v1"


@dataclass(frozen=True)
class FaultConfig:
    """Invocation identity and rate; never include a system or experiment name."""

    task_id: str = ""
    rate: float = 0.0
    seed: int = 4015
    rep: int = 0

    def __post_init__(self) -> None:
        if isinstance(self.rate, bool) or not math.isfinite(self.rate) or not 0 <= self.rate <= 1:
            raise ValueError("Fault rate must be finite and in [0, 1]")
        if not isinstance(self.task_id, str) or (self.rate > 0 and not self.task_id):
            raise ValueError("A nonzero fault rate requires a task_id")
        if type(self.seed) is not int or type(self.rep) is not int or self.rep < 0:
            raise ValueError("Fault seed must be an integer and rep must be a nonnegative integer")

    def to_dict(self) -> dict:
        """Return schedule provenance suitable for a run record."""
        return dict(asdict(self), schedule_version=SCHEDULE_VERSION)


def schedule_hash(namespace: str, config: FaultConfig, tool: str, k: int) -> int:
    """Hash compact UTF-8 JSON [namespace, seed, task_id, rep, tool, k]."""
    if namespace not in ("fault", "class") or type(k) is not int or k < 1:
        raise ValueError("Expected fault/class namespace and a 1-based tool call index")
    identity = [namespace, config.seed, config.task_id, config.rep, tool, k]
    encoded = json.dumps(identity, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8")
    return int.from_bytes(hashlib.sha256(encoded).digest(), "big")


def scheduled_fault(config: FaultConfig, tool: str, k: int) -> str | None:
    """Select from the frozen class order, with independent fault/class hashes."""
    # Integer comparison is the exact u < rate test, including rates 0 and 1.
    numerator, denominator = config.rate.as_integer_ratio()
    if schedule_hash("fault", config, tool, k) * denominator >= numerator * 2**256:
        return None
    return CLASSES[schedule_hash("class", config, tool, k) % len(CLASSES)]


@dataclass(frozen=True)
class FaultEvent:
    """One fault actually applied to one invocation, including persistent replay."""

    tool: str
    k: int
    fault_class: str
    recoverable: bool
    trigger_k: int
    persistent: bool

    def to_dict(self) -> dict:
        """Use the evaluation contract's 'class' field."""
        value = asdict(self)
        value["class"] = value.pop("fault_class")
        return value


class FaultInjector:
    """Counters, live revisions, active persistent faults and evidence for one run.

    The first persistent class on a tool remains its active class for the run;
    later invocations apply it without drawing another fault for that tool.
    Invalid targets fail explicitly, before the tool is called. They are never
    silently resampled or represented as a realised fault.
    """

    def __init__(self, catalog: Catalog, config: FaultConfig | None = None):
        self.catalog = catalog
        self.config = config or FaultConfig()
        self.counts: Counter[str] = Counter()
        self.active: dict[str, tuple[str, int, bool]] = {}
        self.events: list[FaultEvent] = []
        self.rejected: list[dict] = []

    @property
    def recoverable(self) -> bool | None:
        """None means no realised fault or an unsupported experiment target."""
        if not self.events or self.rejected:
            return None
        return all(event.recoverable for event in self.events)

    def live_revision(self, tool: str) -> int:
        """Return a run-local revision without mutating the shared catalog."""
        if self.active.get(tool, (None,))[0] == "schema_drift":
            return 2
        spec = self.catalog.get(tool)
        return spec.revision if spec is not None else 1

    def _unsupported(self, tool: str, k: int, fault: str, reason: str) -> None:
        self.rejected.append({"tool": tool, "k": k, "class": fault, "reason": reason})
        raise RuntimeFailure("unsupported_fault_target", reason)

    def _malformed(self, tool: str, k: int, output: Any) -> Any:
        schema = self.catalog.describe(tool, self.live_revision(tool))["output_schema"]
        validator = Draft202012Validator(schema)
        candidates = []
        if isinstance(output, dict):
            for field in sorted(schema.get("required", [])):
                truncated = deepcopy(output)
                truncated.pop(field, None)
                candidates.append(truncated)
        candidates.extend([None, {}, [], "malformed output", 0, False])
        # Violate both schemas so corruption cannot be mistaken for schema drift.
        declared = Draft202012Validator(self.catalog.describe(tool)["output_schema"])
        for candidate in candidates:
            if not validator.is_valid(candidate) and not declared.is_valid(candidate):
                return candidate
        self._unsupported(tool, k, "malformed_output", f"No deterministic invalid output for {tool}")

    def call(self, tool: str, args: dict) -> Any:
        """Count an attempted invocation and apply a fault around the real tool."""
        self.counts[tool] += 1
        k = self.counts[tool]
        active = self.active.get(tool)
        fault = active[0] if active else scheduled_fault(self.config, tool, k)
        if fault is None:
            return self.catalog.call(tool, **args)
        if fault not in CLASSES:
            raise ValueError(f"Unknown fault class: {fault}")
        spec = self.catalog.get(tool)
        if fault == "schema_drift":
            old, new = spec.drift if spec.drift else (None, None)
            schema = spec.output_schema
            if (old is None or old == new or old not in schema.get("required", [])
                    or old not in schema.get("properties", {}) or new in schema.get("properties", {})):
                self._unsupported(tool, k, fault, f"{tool} has no supported required-field drift revision; team policy pending")
        recoverable = active[2] if active else (fault not in ("unavailable", "persistent_error") or any(
            alternate in self.catalog for alternate in spec.alternates))
        trigger_k = active[1] if active else k
        if fault in PERSISTENT:
            self.active[tool] = (fault, trigger_k, recoverable)
        event = FaultEvent(tool, k, fault, recoverable, trigger_k, fault in PERSISTENT)
        if fault in ("timeout", "unavailable", "persistent_error"):
            self.events.append(event)
            if fault == "timeout":
                raise ToolTimeout(f"Injected timeout for {tool} call {k}")
            if fault == "unavailable":
                raise ToolUnavailable(f"Injected unavailable tool: {tool}")
            raise ToolError("500")
        if fault == "schema_drift":
            # Switching the live revision is itself an applied persistent fault,
            # even if the underlying tool subsequently raises an exception.
            self.events.append(event)
        result = self.catalog.call(tool, **args)
        if fault == "schema_drift":
            result = apply_drift(spec, result)
        else:
            result = self._malformed(tool, k, result)
            self.events.append(event)
        return result
