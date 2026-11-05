"""Capture full call provenance and share initial responses without hiding usage."""

from copy import deepcopy
from dataclasses import asdict, is_dataclass
from types import SimpleNamespace

from typedflow.experiments.conditions import fingerprint


def usage_record(result, purpose, identity, messages, *, error=None):
    """Optional usage is explicit; legacy stubs retain their provided numeric counts."""
    usage = getattr(result, "usage", result)
    return {"purpose": purpose, "in_tokens": getattr(usage, "in_tokens", None),
            "out_tokens": getattr(usage, "out_tokens", None), "latency_ms": getattr(usage, "latency_ms", None),
            "cache_hit": getattr(usage, "cache_hit", False), "model": identity["model"],
            "digest": identity["digest"], "messages_sha256": fingerprint(messages),
            "messages": deepcopy(messages), "error": error}


class CapturedLLM:
    """Record messages/usage and optionally memoize only initial-generation calls."""

    def __init__(self, llm, identity, *, memo=None):
        self.llm, self.identity, self.memo = llm, identity, memo
        self.profile = getattr(llm, "profile", SimpleNamespace(max_output_tokens=1500))
        self.calls = []
        self.records: list[dict] = []

    def complete(self, messages, purpose, rep=0):
        """Reuse exact response identities across systems, preserving repetitions."""
        key = fingerprint([self.identity, messages, purpose, rep])
        if self.memo is not None and key in self.memo:
            result = deepcopy(self.memo[key])
            original = getattr(result, "usage", result)
            values = asdict(original) if is_dataclass(original) else vars(original).copy()
            values["cache_hit"] = True
            result.usage = SimpleNamespace(**values)
        else:
            previous = len(getattr(self.llm, "calls", []))
            try:
                result = self.llm.complete(messages, purpose, rep)
            except Exception as exc:
                calls = getattr(self.llm, "calls", [])
                usage = calls[-1] if len(calls) > previous else None
                record = usage_record(usage, purpose, self.identity, messages, error=str(exc))
                record["rep"] = rep
                self.records.append(record)
                self.calls.append(SimpleNamespace(**record))
                raise
            if self.memo is not None:
                self.memo[key] = deepcopy(result)
        record = usage_record(result, purpose, self.identity, messages)
        record["rep"] = rep
        self.records.append(record)
        self.calls.append(SimpleNamespace(**record))
        return result


def logical_totals(records: list[dict]) -> dict:
    """Compute logical and new-inference totals; unknown counts never become known zeroes."""
    known = lambda value: type(value) is int and value >= 0
    complete = all(known(r["in_tokens"]) and known(r["out_tokens"]) for r in records)
    total = lambda key, items: sum(r[key] for r in items if known(r.get(key)))
    fresh = [record for record in records if not record["cache_hit"]]
    return {"in_tokens": total("in_tokens", records), "out_tokens": total("out_tokens", records),
            "inference_in_tokens": total("in_tokens", fresh), "inference_out_tokens": total("out_tokens", fresh),
            "usage_complete": complete,
            "llm_calls_by_purpose": {purpose: sum(r["purpose"] == purpose for r in records)
                                     for purpose in ("generate", "format_repair", "regenerate", "repair", "replan")}}
