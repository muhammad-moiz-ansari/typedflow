"""In-memory store for side-effecting tools; reset per run."""
from __future__ import annotations

from typing import Any

STORE: dict[str, Any] = {"tickets": {}, "meetings": {}}


def reset() -> None:
    """Clear all side-effect state (call at the start of every run)."""
    STORE.clear()
    STORE.update({"tickets": {}, "meetings": {}})
