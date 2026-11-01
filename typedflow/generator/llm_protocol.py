"""Minimal LLM interface the generator needs.

Moiz's ``typedflow/llm/base.py`` adapters should satisfy this Protocol (or be wrapped).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass
class LLMResult:
    text: str
    in_tokens: int = 0
    out_tokens: int = 0
    latency_ms: float = 0.0


class LLM(Protocol):
    """purpose in {generate, regenerate, format_repair, repair, policy}."""

    def complete(self, messages: list[dict], purpose: str, rep: int = 0) -> LLMResult: ...
