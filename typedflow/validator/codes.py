"""Issue and report types shared by all validators."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel


class Issue(BaseModel):
    """One validator finding. ``hint`` is fed back to the regenerator."""

    code: str
    severity: Literal["error", "warning"] = "error"
    json_pointer: str = ""
    message: str
    hint: str = ""

    def render(self) -> str:
        """Format as ``code: message — hint`` for the regeneration prompt."""
        from typedflow.validator.hints import logic_hint
        hint = logic_hint(self.code, self.hint)
        return f"{self.code}: {self.message}" + (f" — {hint}" if hint else "")


class ValidationReport(BaseModel):
    valid: bool
    errors: list[Issue] = []
    warnings: list[Issue] = []

    @property
    def codes(self) -> set[str]:
        return {i.code for i in self.errors}
