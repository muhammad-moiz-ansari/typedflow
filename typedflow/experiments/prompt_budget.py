"""Offline prompt-size check against each model profile's context window (item L4).

Builds the first-attempt generation prompt for every task of a split and
estimates its token count, then compares it with the room left in the profile's
context after reserving the output cap::

    room = num_ctx - max_output_tokens

No model is called. ``chars_per_token`` is an estimate; compare it with the real
``prompt_eval_count`` of a live pilot before trusting a margin. Prompts that do
not fit are reported, never truncated.

    python -m typedflow.experiments.prompt_budget --split dev
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DOMAINS = ("crm", "product", "scheduling")
REPRESENTATIONS = ("tfsm", "tfdag")


def prompt_sizes(split: str, domains=DOMAINS, representations=REPRESENTATIONS) -> list[dict]:
    """Character length of every generation prompt for ``split``."""
    from typedflow.catalog import load_domains
    from typedflow.generator.generator import build_prompt
    from typedflow.tasks.build_tasks import build_domains

    built = build_domains(list(domains))
    rows = []
    for domain in domains:
        catalog = load_domains(("common", domain))
        for task in (t for t in built[domain] if t["split"] == split):
            for representation in representations:
                prompt = build_prompt(task, catalog, representation)
                rows.append({"domain": domain, "task": task["task_id"], "representation": representation,
                             "chars": len(prompt)})
    return rows


def room(profile: dict) -> int:
    """Prompt tokens that fit once the output cap is reserved."""
    return int(profile["num_ctx"]) - int(profile["max_output_tokens"])


def summarize(rows: list[dict], profiles: dict[str, dict], chars_per_token: float) -> dict:
    """Per profile and representation: size statistics and how many prompts do not fit."""
    out: dict = {"chars_per_token": chars_per_token, "profiles": {}}
    for name, profile in profiles.items():
        budget = room(profile)
        entry = {"model": profile["model"], "num_ctx": profile["num_ctx"],
                 "max_output_tokens": profile["max_output_tokens"], "prompt_token_room": budget,
                 "representations": {}}
        for representation in sorted({r["representation"] for r in rows}):
            tokens = [r["chars"] / chars_per_token for r in rows if r["representation"] == representation]
            over = [r["task"] for r in rows if r["representation"] == representation
                    and r["chars"] / chars_per_token > budget]
            entry["representations"][representation] = {
                "prompts": len(tokens), "min_tokens": round(min(tokens)), "median_tokens": round(statistics.median(tokens)),
                "max_tokens": round(max(tokens)), "over_budget": len(over), "over_budget_tasks": over,
                "fits_all": not over, "headroom_at_max": round(budget - max(tokens))}
        out["profiles"][name] = entry
    return out


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--models", type=Path, default=ROOT / "configs/models.yaml")
    parser.add_argument("--split", choices=("dev", "test"), default="dev")
    parser.add_argument("--chars-per-token", type=float, default=3.4,
                        help="Measured on qwen3.5:4b generation prompts: 3.43-3.44 (default 3.4, slightly conservative)")
    parser.add_argument("--json", action="store_true", help="Print JSON instead of a table")
    args = parser.parse_args(argv)
    config = json.loads(args.models.read_text(encoding="utf-8-sig"))
    result = summarize(prompt_sizes(args.split), config["models"], args.chars_per_token)
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"split={args.split} chars_per_token={args.chars_per_token}")
        for name, entry in result["profiles"].items():
            print(f"\n{name} ({entry['model']}): context {entry['num_ctx']}, output cap {entry['max_output_tokens']},"
                  f" prompt room {entry['prompt_token_room']} tokens")
            for representation, s in entry["representations"].items():
                flag = "OK" if s["fits_all"] else f"{s['over_budget']} OVER"
                print(f"  {representation}: {s['prompts']} prompts, tokens min/median/max "
                      f"{s['min_tokens']}/{s['median_tokens']}/{s['max_tokens']}, headroom {s['headroom_at_max']} -> {flag}")
    return 0 if all(s["fits_all"] for e in result["profiles"].values() for s in e["representations"].values()) else 3


if __name__ == "__main__":
    sys.exit(main())
