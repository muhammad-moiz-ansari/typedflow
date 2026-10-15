from __future__ import annotations

import json
import os
import urllib.request
from typing import Any

from .model import Workflow


SYSTEM_PROMPT = """Generate one executable workflow as JSON. Use only the supplied tools. Each node must contain id, tool, args, and depends_on. References use $node.field syntax. The graph must be acyclic and output_node must name the final node. Return JSON only."""


class OpenAICompatibleGenerator:
    """Minimal provider adapter for the Phase 1 integration contract.

    It is intentionally not invoked by the deterministic evaluation script.
    """

    def __init__(self, tool_descriptions: list[dict[str, Any]]):
        self.api_key = os.environ.get("OPENAI_API_KEY", "")
        self.base_url = os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1")
        self.model = os.environ.get("OPENAI_MODEL", "gpt-4.1-mini")
        self.tool_descriptions = tool_descriptions

    def generate(self, objective: str) -> Workflow:
        if not self.api_key:
            raise RuntimeError("OPENAI_API_KEY is not configured")
        payload = {
            "model": self.model,
            "temperature": 0,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": json.dumps({"objective": objective, "tools": self.tool_descriptions}),
                },
            ],
            "response_format": {"type": "json_object"},
        }
        request = urllib.request.Request(
            f"{self.base_url.rstrip('/')}/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(request, timeout=90) as response:
            body = json.loads(response.read().decode("utf-8"))
        return Workflow.from_dict(json.loads(body["choices"][0]["message"]["content"]))
