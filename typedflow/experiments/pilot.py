"""Dev-only Moiz pilot frontend; production experiment orchestration stays with the team."""

import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sqlite3
from time import perf_counter
from unittest.mock import patch

from typedflow.experiments.conditions import conditions, fingerprint, validate_record
from typedflow.llm.cache import SQLiteCache
from typedflow.llm.ollama import OllamaAdapter
from typedflow.llm.profiles import load_profile


def dag_fixture(spec):
    """Convert an explicitly linear manual fixture for the stubbed B0 smoke path."""
    if any(t.get("guard") or "action" not in t for t in spec["transitions"]):
        raise ValueError("Stub B0 smoke needs an explicitly linear manual fixture")
    mapping = {t["action"]["output_key"]: f"n{i:02d}" for i, t in enumerate(spec["transitions"])}
    def rewrite(value):
        value = deepcopy(value)
        if "ref" in value:
            root, *rest = value["ref"].split(".")
            value["ref"] = ".".join([mapping.get(root, root), *rest])
        return value
    nodes = []
    for index, transition in enumerate(spec["transitions"]):
        action = transition["action"]
        nodes.append({"id": f"n{index:02d}", "tool": action["tool"],
                      "args": {key: rewrite(value) for key, value in action["args"].items()},
                      "deps": [f"n{index-1:02d}"] if index else []})
    return {"spec_version": "tfdag/1", "inputs": deepcopy(spec["inputs"]), "nodes": nodes,
            "output": rewrite(spec["output"])}


class ManualFixtureTransport:
    """An explicitly labeled stub, not a model or reference solver."""

    def __init__(self, profile, fixtures):
        self.profile, self.fixtures = profile, fixtures
        self.chat_calls = 0

    def __call__(self, path, payload):
        if path == "/api/version":
            return {"version": self.profile.ollama_version}
        if path == "/api/tags":
            return {"models": [{"name": self.profile.model, "digest": self.profile.digest,
                                "details": {"quantization_level": self.profile.quantization}}]}
        if path != "/api/chat":
            raise ValueError("Unexpected stub endpoint")
        self.chat_calls += 1
        messages = payload["messages"]
        if messages[0]["role"] == "system" and "repair decision" in messages[0]["content"]:
            answer = {"decision": "abstain", "reason": "Manual-fixture dev stub does not emulate repair quality"}
        else:
            text = "\n".join(message["content"] for message in messages)
            matches = [(objective, plan) for objective, plan in self.fixtures.items() if objective in text]
            if len(matches) != 1:
                raise ValueError("Stub prompt did not identify one selected dev fixture")
            answer = dag_fixture(matches[0][1]) if "tfdag/1" in text else matches[0][1]
        return {"model": self.profile.model, "done": True, "done_reason": "stop",
                "message": {"content": json.dumps(answer)}, "prompt_eval_count": 100, "eval_count": 30}


def open_cache(path: Path, provenance: dict):
    """Prevent stub responses from ever being reused as purported live evidence."""
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(provenance, sort_keys=True)
    if path.exists():
        with sqlite3.connect(path) as existing:
            tables = {row[0] for row in existing.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if "moiz_cache_provenance" in tables:
                previous = existing.execute("SELECT value FROM moiz_cache_provenance WHERE id=1").fetchone()
                if not previous or previous[0] != text:
                    raise ValueError("Cache evidence origin/profile/fixture mismatch; choose the matching dedicated cache")
            elif (tables - {"completions_v1"} or
                  ("completions_v1" in tables and existing.execute("SELECT count(*) FROM completions_v1").fetchone()[0])):
                raise ValueError("Existing cache has no verified evidence origin; use a fresh dedicated cache")
    cache = SQLiteCache(path)
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE IF NOT EXISTS moiz_cache_provenance (id INTEGER PRIMARY KEY, value TEXT NOT NULL)")
        previous = db.execute("SELECT value FROM moiz_cache_provenance WHERE id=1").fetchone()
        if previous and previous[0] != text:
            raise ValueError("Cache evidence origin/profile/fixture mismatch; choose the matching dedicated cache")
        if not previous:
            if db.execute("SELECT count(*) FROM completions_v1").fetchone()[0]:
                raise ValueError("Existing cache has no verified evidence origin; use a fresh dedicated cache")
            db.execute("INSERT INTO moiz_cache_provenance VALUES (1, ?)", (text,))
    return cache


def write_dev_pilot(adapter, tasks, selected_conditions, out_dir: Path, reporting, metadata=None):
    """Write fresh dev evidence; reject held-out inputs, duplicates and invalid pooling."""
    tasks, selected_conditions = list(tasks), list(selected_conditions)
    if not tasks or any(task["split"] != "dev" for task in tasks):
        raise ValueError("This pilot frontend accepts dev tasks only")
    if len({task["task_id"] for task in tasks}) != len(tasks) or not selected_conditions:
        raise ValueError("Expected distinct tasks and nonempty conditions")
    ids = [adapter.condition_id(c) for c in selected_conditions]
    if len(set(ids)) != len(ids):
        raise ValueError("Duplicate conditions would duplicate run IDs")
    out_dir.mkdir(parents=True, exist_ok=False)
    rows = []
    manifest = {"evidence_kind": adapter.evidence_kind, "split": "dev", "repetitions": [0],
                "model_profile": adapter.profile, "provenance": adapter.provenance,
                "metadata": metadata or {}, "live_grid_wall_time_estimate": None,
                "timing_note": "Stub/cache timings cannot estimate live model grid duration",
                "full_grid_executed": False, "status": "running"}
    began = perf_counter()
    try:
        with (out_dir / "runs.jsonl").open("x", encoding="utf-8", newline="\n") as handle:
            for condition in selected_conditions:
                for task in tasks:
                    row = adapter.run_condition(task, condition, rep=0)
                    validate_record(row)
                    if (row["condition_id"] != adapter.condition_id(condition)
                            or row["task_sha256"] != fingerprint(task) or row["split"] != "dev"):
                        raise ValueError("Adapter returned a record for another task or condition")
                    rows.append(row)
                    handle.write(json.dumps(row, allow_nan=False) + "\n")
                    handle.flush()
        if any(not row["experiment_valid"] for row in rows):
            manifest.update(status="reporting_blocked", reason="Unsupported fault targets or incomplete model usage; no rows silently excluded")
        else:
            reporting(rows, out_dir / "tables")
            manifest["status"] = "complete"
    except Exception as exc:
        manifest.update(status="failed", error=str(exc))
        raise
    finally:
        manifest.update(runs=len(rows), conditions=len(selected_conditions), elapsed_ms=(perf_counter() - began) * 1000,
                        oracle_failures=sum(not row["outcome"]["oracle_pass"] for row in rows),
                        invalid_runs=sum(not row["experiment_valid"] for row in rows))
        (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def main(argv=None):
    """Run small dev pilots explicitly in stub, offline-stub, live or offline-live mode."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("stub", "offline-stub", "live", "offline-live"), default="stub")
    parser.add_argument("--allow-live", action="store_true")
    parser.add_argument("--models", type=Path, required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--experiments", nargs="+", choices=("g2", "g2x", "g3", "abl"), required=True)
    parser.add_argument("--domains", nargs="+", choices=("crm", "product", "scheduling"), default=["crm", "product", "scheduling"])
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args(argv)
    if args.mode == "live" and not args.allow_live:
        parser.error("Live inference requires explicit --allow-live; use stub/offline mode in this session")
    model_config = json.loads(args.models.read_text(encoding="utf-8-sig"))
    expected_key = model_config["secondary"] if args.experiments == ["g2x"] else model_config["primary"]
    if args.model != expected_key or ("g2x" in args.experiments and args.experiments != ["g2x"]):
        parser.error("Run primary experiments and secondary g2x sequentially in separate model invocations")
    if len(set(args.experiments)) != len(args.experiments) or len(set(args.domains)) != len(args.domains):
        parser.error("Duplicate experiment/domain selection")
    profile = load_profile(args.models, args.model)
    # This dev CLI never uses citation validation. Suppress only its upstream
    # eager resource fetch so even --mode stub stays offline during import.
    with patch("nltk.download", return_value=False):
        from typedflow.experiments.moiz import MoizSystems
    try:
        from typedflow.tasks.build_tasks import build_domains
        from typedflow.eval.oracle import evaluate
        from typedflow.eval.tables import build_tables
    except ImportError as exc:
        parser.error(f"Team integration missing: {exc}. Prepare an isolated copy with experiments.assemble first.")
    built = build_domains(args.domains)
    tasks = [next(t for t in built[domain] if t["split"] == "dev") for domain in args.domains]
    root = Path(__file__).resolve().parents[2]
    fixtures = {task["objective"]: json.loads((root / "typedflow/baselines/manual" /
                f"{task['domain']}_{task['template']}.json").read_text()) for task in tasks}
    stubbed = args.mode in ("stub", "offline-stub")
    kind = "stubbed_dev_pilot" if stubbed else "local_model_dev_pilot"
    cache = open_cache(args.cache, {"evidence_kind": kind, "profile_sha256": fingerprint(profile.model_dump()),
                                    "fixture_sha256": fingerprint(fixtures) if stubbed else None})
    offline = args.mode.startswith("offline")
    def forbidden(*args):
        raise AssertionError("Offline replay attempted provider access")
    transport = forbidden if offline else ManualFixtureTransport(profile, fixtures) if stubbed else None
    llm = OllamaAdapter(profile, cache=cache, offline=offline, transport=transport)
    from typedflow.catalog import load_domains
    from typedflow.experiments.assemble import tree_hash
    provenance_path = root / "integration-provenance.json"
    if not provenance_path.exists():
        parser.error("A provenance manifest from experiments.assemble is required by this dev frontend")
    provenance = json.loads(provenance_path.read_text())
    if provenance["source_sha256"] != tree_hash(root / "typedflow"):
        parser.error("Integrated source changed after assembly; prepare a fresh copy")
    import sherpa_ai
    if not provenance.get("sherpa_sha") or provenance["sherpa_source_sha256"] != tree_hash(Path(sherpa_ai.__file__).resolve().parent):
        parser.error("Actual Sherpa source does not match the integration provenance")
    catalog = load_domains(("common", *args.domains))
    adapter = MoizSystems(llm, profile.model_dump(), args.model, catalog, evaluate, provenance, evidence_kind=kind)
    selected = [condition for exp in args.experiments for condition in conditions(exp, args.model)]
    summary = write_dev_pilot(adapter, tasks, selected, args.out_dir, build_tables,
                              {"access_mode": args.mode, "nltk_download_suppressed": True,
                               "sampling": "first declared dev case per selected domain", "freeze_confirmed": False})
    print(json.dumps({key: summary[key] for key in ("status", "runs", "conditions", "oracle_failures", "invalid_runs")}))
    return 0 if summary["status"] == "complete" else 2


if __name__ == "__main__":
    raise SystemExit(main())
