"""Canonical resumable runner for the executable-track grids (g1, g2, g2x, g3, abl).

Safe by default: without ``--allow-live`` the model is replayed from the SQLite
cache only, so a cache miss fails explicitly instead of calling Ollama. Runs are
appended to ``runs.jsonl`` one at a time; re-running the same command skips run
ids that already exist, so an interrupted grid resumes where it stopped.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
from pathlib import Path
from time import perf_counter

from typedflow.experiments.conditions import conditions, fingerprint, validate_record

ROOT = Path(__file__).resolve().parents[2]
FREEZE_TAG = "v1-freeze"
DOMAINS = ("crm", "product", "scheduling")


def _git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, check=True, capture_output=True, text=True).stdout.strip()


def collect_provenance() -> dict:
    """Identify the exact source that produced a run (code, Sherpa pin, Sherpa source)."""
    from typedflow.experiments.assemble import tree_hash
    import sherpa_ai
    pin = re.search(r"sherpa@([0-9a-f]{40})", (ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    return {"git_sha": _git("rev-parse", "HEAD"), "git_dirty": bool(_git("status", "--porcelain", "--", "typedflow", "configs", "data")),
            "sherpa_sha": pin.group(1) if pin else None,
            "source_sha256": tree_hash(ROOT / "typedflow"),
            "sherpa_source_sha256": tree_hash(Path(sherpa_ai.__file__).resolve().parent),
            "source_mode": "integrated_checkout"}


def frozen() -> bool:
    """True only when the freeze tag points at the checked-out commit."""
    try:
        return _git("rev-parse", f"{FREEZE_TAG}^{{commit}}") == _git("rev-parse", "HEAD")
    except subprocess.CalledProcessError:
        return False


def select_conditions(exp: str, model: str, rates=None):
    return conditions(exp, model, rates=rates)


def run_grid(adapter, tasks, selected, out_dir: Path, reps, reporting, metadata=None) -> dict:
    """Run every (rep, task, condition) not already on disk and append it to runs.jsonl."""
    tasks, selected, reps = list(tasks), list(selected), list(reps)
    if not reps or len(set(reps)) != len(reps) or any(type(rep) is not int or rep < 0 for rep in reps):
        raise ValueError('Expected distinct nonnegative repetitions')
    ids = [adapter.condition_id(c) for c in selected]
    if not tasks or not selected or len(set(ids)) != len(ids):
        raise ValueError("Expected tasks and distinct, nonempty conditions")
    if len({t["task_id"] for t in tasks}) != len(tasks) or len({t["split"] for t in tasks}) != 1:
        raise ValueError("Expected distinct tasks from one split")
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "runs.jsonl"
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()] if path.exists() else []
    done = {row["run_id"] for row in rows}
    planned = {fingerprint([adapter.condition_id(c), fingerprint(t), rep, adapter.provenance])[:32]
               for t in tasks for c in selected for rep in reps}
    plan_hash = fingerprint(sorted(planned))
    old_manifest = out_dir / 'manifest.json'
    if old_manifest.exists():
        previous = json.loads(old_manifest.read_text(encoding='utf-8'))
        if previous.get('planned_run_ids_sha256') != plan_hash:
            raise ValueError('Resume requires the same source, tasks, conditions, model profile and repetitions; '
                             'plan manifest differs or is legacy; use a fresh output directory')
    if len(done) != len(rows) or not done <= planned:
        raise ValueError("Resume requires the same source, tasks, conditions, model profile and repetitions; use a fresh output directory")
    for row in rows:
        validate_record(row)
    resumed, began = len(rows), perf_counter()
    manifest = {"evidence_kind": adapter.evidence_kind, "split": tasks[0]["split"], "repetitions": reps,
                "planned_run_ids_sha256": plan_hash,
                "model_profile": adapter.profile, "provenance": adapter.provenance, "metadata": metadata or {},
                "planned_runs": len(tasks) * len(selected) * len(reps), "resumed_runs": resumed, "status": "running"}
    try:
        with path.open("a", encoding="utf-8", newline="\n") as handle:
            for rep in reps:
                for task in tasks:
                    for condition in selected:
                        run_id = fingerprint([adapter.condition_id(condition), fingerprint(task), rep, adapter.provenance])[:32]
                        if run_id in done:
                            continue
                        row = adapter.run_condition(task, condition, rep=rep)
                        validate_record(row)
                        if row["run_id"] != run_id:
                            raise ValueError("Run identity changed between planning and execution")
                        rows.append(row)
                        done.add(run_id)
                        handle.write(json.dumps(row, allow_nan=False) + "\n")
                        handle.flush()
        invalid = sum(not row["experiment_valid"] for row in rows)
        if invalid:
            manifest.update(status="reporting_blocked", reason="Invalid rows kept in runs.jsonl; none silently excluded")
        else:
            reporting(rows, out_dir / "tables")
            manifest["status"] = "complete"
    except Exception as exc:
        manifest.update(status="failed", error=str(exc))
        raise
    finally:
        manifest.update(runs=len(rows), new_runs=len(rows) - resumed, elapsed_ms=(perf_counter() - began) * 1000,
                        oracle_failures=sum(not r["outcome"]["oracle_pass"] for r in rows),
                        invalid_runs=sum(not r["experiment_valid"] for r in rows))
        (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exp", choices=("g1", "g2", "g2x", "g3", "abl"), required=True)
    parser.add_argument("--models", type=Path, default=ROOT / "configs/models.yaml")
    parser.add_argument("--model", help="Profile key; defaults to primary (secondary for g2x)")
    parser.add_argument("--split", choices=("dev", "test"), default="dev")
    parser.add_argument("--domains", nargs="+", choices=DOMAINS, default=list(DOMAINS))
    parser.add_argument("--reps", type=int, default=3)
    parser.add_argument("--rates", type=float, nargs="+", help="Fault rates for g2/g2x; default 0 0.25")
    parser.add_argument("--limit-tasks", type=int, help="Use only the first N tasks per domain (pilots)")
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--allow-live", action="store_true", help="Call Ollama on cache misses; default is replay only")
    parser.add_argument("--allow-unfrozen", action="store_true", help="Permit test split without the v1-freeze tag at HEAD")
    parser.add_argument("--allow-dirty", action="store_true", help="Permit uncommitted changes in typedflow/configs/data")
    args = parser.parse_args(argv)

    config = json.loads(args.models.read_text(encoding="utf-8-sig"))
    model = args.model or (config["secondary"] if args.exp == "g2x" else config["primary"])
    if args.exp != "g1" and (args.exp == "g2x") != (model == config["secondary"]):
        parser.error("g2x runs the secondary profile; g2/g3/abl run the primary (g1 runs either, one model at a time)")
    if args.split == "test" and not (frozen() or args.allow_unfrozen):
        parser.error(f"Test split requires tag {FREEZE_TAG} at HEAD (never tune on test); --allow-unfrozen overrides")
    provenance = collect_provenance()
    if provenance["git_dirty"] and not args.allow_dirty:
        parser.error("Uncommitted changes in typedflow/configs/data; commit them or pass --allow-dirty (not for frozen runs)")

    from typedflow.catalog import load_domains
    from typedflow.eval.oracle import evaluate
    from typedflow.eval.tables import build_tables
    from typedflow.experiments.pilot import open_cache
    from typedflow.llm.ollama import OllamaAdapter
    from typedflow.llm.profiles import load_profile
    from typedflow.tasks.build_tasks import build_domains
    from typedflow.experiments.moiz import MoizSystems

    profile = load_profile(args.models, model)
    built = build_domains(args.domains)
    tasks = [t for d in args.domains for t in [x for x in built[d] if x["split"] == args.split][:args.limit_tasks]]
    kind = "local_model_run"
    cache = open_cache(args.cache, {"evidence_kind": kind, "profile_sha256": fingerprint(profile.model_dump()), "fixture_sha256": None})
    llm = OllamaAdapter(profile, cache=cache, offline=not args.allow_live)
    adapter = MoizSystems(llm, profile.model_dump(), model, load_domains(("common", *args.domains)),
                          evaluate, provenance, evidence_kind=kind)
    summary = run_grid(adapter, tasks, select_conditions(args.exp, model, args.rates), args.out_dir,
                       range(args.reps), build_tables,
                       {"access_mode": "live" if args.allow_live else "offline_replay", "frozen": frozen(),
                        "domains": args.domains, "limit_tasks": args.limit_tasks})
    print(json.dumps({k: summary[k] for k in ("status", "runs", "new_runs", "planned_runs", "oracle_failures", "invalid_runs")}))
    return 0 if summary["status"] == "complete" else 2


if __name__ == "__main__":
    raise SystemExit(main())
