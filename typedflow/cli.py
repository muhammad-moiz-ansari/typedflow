"""``typedflow`` command line. Subcommands are added by each owner; this one: ``validate``."""
from __future__ import annotations

import argparse
import json
import sys

from typedflow.validator import tfdag, tfsm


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
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
