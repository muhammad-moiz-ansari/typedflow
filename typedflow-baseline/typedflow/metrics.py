from __future__ import annotations

from statistics import mean
from typing import Any

from .executor import ExecutionResult


def summarize_results(results: list[ExecutionResult]) -> dict[str, Any]:
    total = len(results)
    valid = sum(not result.validation_issues for result in results)
    successful = sum(result.success for result in results)
    recovered = sum(result.recovered_failures for result in results)
    return {
        "cases": total,
        "validity_rate": valid / total if total else 0.0,
        "execution_success_rate": successful / total if total else 0.0,
        "recovered_failures": recovered,
        "mean_tool_calls": mean(result.tool_calls for result in results) if results else 0.0,
        "mean_latency_ms": mean(result.total_ms for result in results) if results else 0.0,
    }
