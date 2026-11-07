"""Rebuild descriptive follow-up inventory and preserve raw physical evidence."""
import hashlib
import json
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
summary = {"evidence_kind": "dev_followup_not_confirmatory", "controlled": {}, "generation": {}}
for folder in sorted(HERE.iterdir()):
    if not folder.is_dir():
        continue
    cases = list(folder.glob("drift-*.json"))
    if cases:
        records = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(folder.glob("*.json"))
                   if p.name != "summary.json"]
        fresh = [c for r in records for c in r["llm_calls"] if not c["cache_hit"]]
        timed = [c["latency_ms"] for c in fresh if c["latency_ms"] is not None]
        summary["controlled"][folder.name] = {
            "cases": len(records), "acceptance_passes": sum(r["acceptance_pass"] for r in records),
            "fresh_calls": len(fresh), "mean_fresh_call_ms": sum(timed) / len(timed) if timed else None,
            "successful_live_patch": any(r["case"] == "drift-approved" and r["acceptance_pass"] for r in records),
            "offline": all(r["offline"] for r in records)}
    rows_file = folder / "runs.jsonl"
    if rows_file.exists():
        rows = [json.loads(s) for s in rows_file.read_text(encoding="utf-8").splitlines()]
        summary["generation"][folder.name] = {
            "rows": len(rows), "oracle_passes": sum(r["outcome"]["oracle_pass"] for r in rows),
            "completed_live_21_row_trial": False,
            "fresh_calls": sum(not c["cache_hit"] for r in rows for c in r["llm_calls"])}
summary["stops"] = {"generation-3000": {"reason": "ram_guard", "available_gib": 0.85},
                    "generation-3000-final": {"reason": "ram_guard", "available_gib": 1.99}}
(HERE / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
files = sorted(p for p in HERE.rglob("*") if p.is_file() and p.suffix in {".json", ".jsonl", ".md", ".py"}
               and p.name != "snapshot-manifest.json")
files += [ROOT / p for p in ("typedflow/repair/controller.py", "typedflow/repair/session.py",
                             "typedflow/eval/run.py", "tools/live_dev_acceptance.py")]
manifest = {}
with zipfile.ZipFile(HERE / "raw-snapshots.zip", "w", zipfile.ZIP_DEFLATED) as archive:
    for p in files:
        relative = p.relative_to(ROOT).as_posix()
        content = p.read_bytes()
        archive.writestr(relative, content)
        manifest[relative] = {"bytes": len(content), "sha256": hashlib.sha256(content).hexdigest()}
(HERE / "snapshot-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
print(json.dumps(summary))
