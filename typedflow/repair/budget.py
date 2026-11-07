"""Run-wide recovery accounting, including failed attempts and cached usage."""

from dataclasses import asdict, dataclass
import json
from pathlib import Path

from typedflow.runtime.errors import RuntimeFailure


@dataclass(frozen=True)
class BudgetLimits:
    """Caps remain fixed throughout hot swaps and replanning."""

    repair_calls: int = 2
    tool_calls: int = 20
    recovery_tokens: int = 4000

    def __post_init__(self):
        if any(type(v) is not int or v < 0 for v in asdict(self).values()):
            raise ValueError("Budget caps must be nonnegative integers")

    @classmethod
    def load(cls, path: str | Path, profile: str = "TF", repair_calls: int | None = None):
        """Read JSON-compatible YAML, overriding only the repair-call cap."""
        data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
        if data.get("config_version") != 1:
            raise ValueError("Unknown budget configuration version")
        settings = dict(data[profile])
        if repair_calls is not None:
            if repair_calls not in data["repair_call_caps"]:
                raise ValueError("Unsupported experiment repair-call cap")
            settings["repair_calls"] = repair_calls
        return cls(**settings)


class RecoveryBudget:
    """Count attempted calls first, and retain actual usage even above a cap."""

    def __init__(self, limits: BudgetLimits):
        self.limits = limits
        self.repair_calls = self.in_tokens = self.out_tokens = 0
        self.usage_known = True
        self.calls: list[dict] = []
        self.preflights: list[dict] = []

    def remaining(self, tool_calls: int) -> dict:
        """Give the controller the current allowance without resetting counters."""
        return {"repair_calls": max(0, self.limits.repair_calls - self.repair_calls),
                "tool_calls": max(0, self.limits.tool_calls - tool_calls),
                "recovery_tokens": max(0, self.limits.recovery_tokens - self.in_tokens - self.out_tokens),
                "usage_known": self.usage_known}

    def check_tool(self, calls: int) -> None:
        """Refuse the next sandbox invocation before it affects the fault schedule."""
        if calls >= self.limits.tool_calls:
            raise RuntimeFailure("budget_exhausted", "Run-wide tool-call cap reached")

    def begin_call(self, estimate: int, *, purpose=None, input_estimate=None, output_reserve=None) -> None:
        """Reserve one attempted controller/replan call before invoking the provider."""
        if type(estimate) is not int or estimate < 0:
            raise ValueError("Recovery token estimates must be nonnegative integers")
        remaining = self.limits.recovery_tokens - self.in_tokens - self.out_tokens
        reason = ("unknown_usage" if not self.usage_known else
                  "call_cap" if self.repair_calls >= self.limits.repair_calls else
                  "token_cap" if estimate > remaining else None)
        self.preflights.append({"purpose": purpose, "input_estimate": input_estimate,
                                "output_reserve": output_reserve, "estimated_tokens": estimate,
                                "remaining_tokens": remaining, "usage_known": self.usage_known,
                                "actual_tokens_so_far": self.in_tokens + self.out_tokens,
                                "calls_so_far": self.repair_calls, "allowed": reason is None,
                                "refusal_reason": reason})
        if reason is not None:
            raise RuntimeFailure("budget_exhausted", "Recovery call or token allowance exhausted")
        self.repair_calls += 1

    def record(self, purpose: str, result=None, error: str | None = None, usage=None) -> None:
        """Account original usage on replay; retain cache-hit information separately."""
        usage = usage if usage is not None else getattr(result, "usage", result)
        incoming = getattr(usage, "in_tokens", None)
        outgoing = getattr(usage, "out_tokens", None)
        valid = lambda v: type(v) is int and v >= 0
        self.in_tokens += incoming if valid(incoming) else 0
        self.out_tokens += outgoing if valid(outgoing) else 0
        self.usage_known &= valid(incoming) and valid(outgoing)
        self.calls.append({"purpose": purpose, "in_tokens": incoming, "out_tokens": outgoing,
                           "latency_ms": getattr(usage, "latency_ms", None),
                           "model": getattr(usage, "model", None), "digest": getattr(usage, "digest", None),
                           "cache_hit": getattr(usage, "cache_hit", False), "usd": 0.0, "error": error})

    def check_usage(self) -> None:
        """Never continue after missing usage or an actual token overrun."""
        if not self.usage_known or self.in_tokens + self.out_tokens > self.limits.recovery_tokens:
            raise RuntimeFailure("budget_exhausted", "Missing usage or actual recovery token cap exceeded")
