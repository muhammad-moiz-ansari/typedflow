"""JSON extraction for LLM outputs."""
from __future__ import annotations

import json
import re
from typing import Any

_FENCE = re.compile(r"^\s*```(?:json)?\s*(.*?)\s*```\s*$", re.S)


def try_parse(text: str) -> tuple[Any, bool]:
    """Parse ``text`` as JSON, tolerating one surrounding Markdown code fence.

    Anything else (prose, trailing text) counts as unparsable and triggers the
    single ``format_repair`` LLM call.
    """
    m = _FENCE.match(text)
    body = m.group(1) if m else text
    try:
        return json.loads(body), True
    except (json.JSONDecodeError, TypeError):
        return None, False
