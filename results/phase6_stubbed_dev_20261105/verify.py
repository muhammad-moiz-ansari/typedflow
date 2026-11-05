"""Verify saved stub pilots/replays using only the Python standard library."""
import hashlib
import json
from pathlib import Path

root = Path(__file__).resolve().parent
summary = {}
for exp, count in (("g2", 30), ("g3", 15), ("abl", 6), ("g2x", 30)):
    def read(folder):
        return [json.loads(line) for line in (folder / "runs.jsonl").read_text().splitlines()]
    original, replay = read(root / exp), read(root / "replay" / exp)
    assert len(original) == len(replay) == count
    assert len({r["run_id"] for r in original}) == count
    for a, b in zip(original, replay):
        for key in ("run_id", "condition_id", "task_sha256", "initial_plan_id", "first_attempt_id",
                    "outcome", "final_store", "faults_realised", "faults_rejected", "spec_versions"):
            assert a[key] == b[key], (exp, key)
        assert a["split"] == "dev" and a["evidence_kind"] == "stubbed_dev_pilot"
        assert a["experiment_valid"] and b["experiment_valid"]
        assert b["cost"]["inference_in_tokens"] == b["cost"]["inference_out_tokens"] == 0
        assert all(call["cache_hit"] for call in b["llm_calls"])
        assert (a["cost"]["in_tokens"], a["cost"]["out_tokens"]) == (b["cost"]["in_tokens"], b["cost"]["out_tokens"])
        if a["fault_rate"] == 0:
            assert a["outcome"]["oracle_pass"]
    for folder in (root / exp, root / "replay" / exp):
        manifest = json.loads((folder / "manifest.json").read_text())
        assert manifest["status"] == "complete" and not manifest["full_grid_executed"]
        table = json.loads((folder / "tables/summary.json").read_text())
        assert sum(c["metrics"]["runs"] for c in table.values()) == count
    summary[exp] = {"runs": count, "oracle_failures": sum(not r["outcome"]["oracle_pass"] for r in original),
                    "invalid_runs": 0, "offline_replay_verified": True,
                    "runs_sha256": hashlib.sha256((root / exp / "runs.jsonl").read_bytes()).hexdigest()}
key = lambda r: (r["task_id"], r["system"], r["fault_rate"])
primary = {key(r): r for r in read(root / "g2")}
for r in read(root / "g2x"):
    assert r["faults_realised"] == primary[key(r)]["faults_realised"]
print(json.dumps(summary, indent=2))
