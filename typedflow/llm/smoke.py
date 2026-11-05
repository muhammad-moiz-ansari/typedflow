"""Run one uncached Ollama compatibility check with a small synthetic prompt."""

import argparse
import json
from dataclasses import asdict

from typedflow.llm.ollama import OllamaAdapter, OllamaError
from typedflow.llm.profiles import load_profile


def main() -> None:
    """Check one installed profile and print the observed response and usage."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True, help="Path to the shared configs/models.yaml")
    parser.add_argument("--profile", required=True, help="Profile name, e.g. qwen35 or qwen3")
    parser.add_argument("--mode", choices=("json", "text"), default="json")
    args = parser.parse_args()
    try:
        adapter = OllamaAdapter(load_profile(args.config, args.profile))
        prompt = ('Return exactly this JSON object: {"ok": true}' if args.mode == "json"
                  else "Respond with exactly the single word ready, in lowercase, without punctuation.")
        result = adapter.complete([{"role": "user", "content": prompt}], "smoke", mode=args.mode)
        value = json.loads(result.text) if args.mode == "json" else result.text.strip()
        if args.mode == "json" and (not isinstance(value, dict) or set(value) != {"ok"}
                                   or value["ok"] is not True):
            raise ValueError("Expected a JSON object with exactly {\"ok\": true}")
        if args.mode == "text" and value != "ready":
            raise ValueError("Expected the text 'ready'")
        if (result.usage.in_tokens is None or result.usage.out_tokens is None
                or result.latency_ms <= 0):
            raise ValueError("Ollama did not report complete token usage and measurable latency")
    except (OllamaError, OSError, ValueError) as exc:
        parser.exit(1, f"Ollama smoke check failed: {exc}\n")
    print(json.dumps({"response": result.text, "usage": asdict(result.usage)}, indent=2))


if __name__ == "__main__":
    main()
