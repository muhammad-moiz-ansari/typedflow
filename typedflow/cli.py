"""Validate, execute and inspect TypedFlow workflows."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from typedflow.validator import tfdag, tfsm


def cmd_inspect(args):
    """Read evidence without importing Sherpa or contacting a model."""
    from typedflow.inspection import load_records, select_record, print_record
    print_record(select_record(load_records(Path(args.recording)), args.run), show=args.show)
    return 0


def cmd_run(args):
    from typedflow.interactive import cmd_run as run
    return run(args)


def cmd_validate(args: argparse.Namespace) -> int:
    """Validate a spec file (tfsm/1 or tfdag/1), optionally against a task."""
    spec = json.load(open(args.spec))
    task = json.load(open(args.task)) if args.task else None
    kind = spec.get("spec_version", "") if isinstance(spec, dict) else ""
    mod = tfdag if kind.startswith("tfdag") else tfsm
    report = mod.validate(spec, task, catalog_revision=args.revision)
    for i in report.errors + report.warnings:
        print(f"{i.severity.upper():7} {i.code} {i.json_pointer or '/'}: {i.message}\n        hint: {i.hint}")
    print("VALID" if report.valid else f"INVALID ({len(report.errors)} errors)")
    return 0 if report.valid else 1


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="typedflow")
    sub = p.add_subparsers(dest="cmd", required=True)
    v = sub.add_parser("validate", help="statically validate a spec")
    v.add_argument("spec")
    v.add_argument("--task", help="task JSON (enables tool/dataflow/type checks)")
    v.add_argument("--revision", type=int, default=1, help="catalog revision (1=declared, 2=drifted)")
    v.set_defaults(fn=cmd_validate)
    r = sub.add_parser("run", help="generate/validate/execute a local workflow")
    r.add_argument("--domain", choices=("crm", "scheduling", "product", "toy_weather"), default="crm")
    r.add_argument("--task", help="task JSON; expected/oracle fields are excluded from prompts")
    r.add_argument("--objective")
    r.add_argument("--inputs", default="{}", help="JSON object")
    r.add_argument("--allowed-tools", nargs="*", help="explicit tool capabilities")
    r.add_argument("--output-schema", help="JSON schema for the final output")
    r.add_argument("--spec", help="start with a saved validated TFSM/DAG instead of generation")
    r.add_argument("--models", help="pinned local Ollama profiles file")
    r.add_argument("--model", help="profile key, e.g. qwen35 or qwen3")
    r.add_argument("--cache", default="tmp/interactive-cache.sqlite")
    r.add_argument("--allow-live", action="store_true", help="permit local Ollama inference; otherwise cache-only")
    r.add_argument("--recovery", choices=("none", "fixed", "model"), default="model")
    r.add_argument("--supervised", action="store_true", help="require approval before recovery changes")
    r.add_argument("--fault-rate", type=float, default=0.0)
    r.add_argument("--rep", type=int, default=0)
    r.add_argument("--out", help="fresh output JSON path")
    r.add_argument("--show", action="store_true", help="include full specs alongside Mermaid diagrams")
    r.set_defaults(fn=cmd_run)
    i = sub.add_parser("inspect", help="inspect recorded JSON/JSONL without execution")
    i.add_argument("recording")
    i.add_argument("--run", help="run ID (required for multi-run JSONL)")
    i.add_argument("--show", action="store_true", help="include full workflow JSON")
    i.set_defaults(fn=cmd_inspect)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.fn(args)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f"typedflow: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
