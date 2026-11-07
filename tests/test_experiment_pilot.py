"""Dev pilot JSONL, exact team reporting, model settings and offline replay."""

import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from typedflow.experiments.assemble import assemble
from typedflow.experiments.conditions import validate_record

ROOT = Path(__file__).resolve().parents[1]


def test_stubbed_dev_pilots_report_and_replay_without_live_access(tmp_path):
    pytest.importorskip("sherpa_ai", reason="Requires pinned Sherpa optional dependency")
    try:
        subprocess.run(["git", "rev-parse", "--verify", "origin/dev-raahim"], cwd=ROOT, check=True, capture_output=True)
    except subprocess.CalledProcessError:
        pytest.skip("Local team ref unavailable; no fetch attempted")
    integrated = tmp_path / "assembled"
    provenance = assemble(ROOT, integrated)
    assert (integrated/'typedflow/eval/tables.py').read_bytes() == (ROOT/'typedflow/eval/tables.py').read_bytes()
    assert provenance["team_sha"] and provenance["source_sha256"]
    # Hosted installs have no ../sherpa checkout: identify the package actually used.
    from typedflow.eval.run import collect_provenance
    installed = collect_provenance()
    assert provenance["sherpa_sha"] == installed["sherpa_sha"]
    assert provenance["sherpa_source_sha256"] == installed["sherpa_source_sha256"]
    with pytest.raises(ValueError):
        assemble(ROOT, integrated)
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    def pilot(model, experiments, output, mode="stub"):
        command = [sys.executable, str(integrated / "run_pilot.py"), "--models", str(integrated / "configs/models.yaml"),
                   "--model", model, "--mode", mode, "--experiments", *experiments,
                   "--cache", str(tmp_path / (model + ".sqlite")), "--out-dir", str(tmp_path / output)]
        result = subprocess.run(command, cwd=ROOT, env=env, capture_output=True, text=True, timeout=120)
        assert result.returncode == 0, result.stdout + result.stderr
        folder = tmp_path / output
        manifest = json.loads((folder / "manifest.json").read_text())
        assert manifest["status"] == "complete" and manifest["invalid_runs"] == 0
        assert manifest["evidence_kind"] == "stubbed_dev_pilot" and not manifest["full_grid_executed"]
        assert manifest["live_grid_wall_time_estimate"] is None
        rows = [json.loads(line) for line in (folder / "runs.jsonl").read_text().splitlines()]
        assert len({row["run_id"] for row in rows}) == len(rows)
        assert {row["split"] for row in rows} == {"dev"} and {row["domain"] for row in rows} == {"crm", "product", "scheduling"}
        for row in rows:
            validate_record(row)
            assert row["experiment_valid"] and row["cost"]["usd"] == 0
            if row["fault_rate"] == 0:
                assert row["outcome"]["oracle_pass"]
        tables = json.loads((folder / "tables/summary.json").read_text())
        assert len(tables) == manifest["conditions"]
        assert sum(value["metrics"]["runs"] for value in tables.values()) == len(rows)
        assert (folder / "tables/conditions.csv").exists()
        return rows
    primary = pilot("qwen35", ["g2", "g3", "abl"], "primary")
    assert len(primary) == 51 and {row["exp_id"] for row in primary} == {"g2", "g3", "abl"}
    secondary = pilot("qwen3", ["g2x"], "secondary")
    assert len(secondary) == 30 and {row["model_profile"]["num_ctx"] for row in secondary} == {4096}
    replay = pilot("qwen35", ["g2", "g3", "abl"], "offline", "offline-stub")
    assert [row["run_id"] for row in primary] == [row["run_id"] for row in replay]
    assert [row["outcome"] for row in primary] == [row["outcome"] for row in replay]
    assert all(row["cost"]["inference_in_tokens"] == 0 for row in replay)
    assert all(call["cache_hit"] for row in replay for call in row["llm_calls"])
    key = lambda row: (row["task_id"], row["system"], row["fault_rate"])
    paired = {key(row): row for row in primary if row["exp_id"] == "g2"}
    for row in secondary:
        assert paired[key(row)]["faults_realised"] == row["faults_realised"]
    # Exercise the unchanged shared reporting CLI/statistics entry points too.
    script = tmp_path / "rebuild_reports.py"
    script.write_text('''
import sys,json
from pathlib import Path
sys.path.insert(0,sys.argv[1])
from typedflow.eval.tables import main
from typedflow.eval.stats import paired_bootstrap,mcnemar_majority
main(['--runs',sys.argv[2],'--out-dir',sys.argv[3]])
rows=[json.loads(line) for line in Path(sys.argv[2]).read_text().splitlines()]
def select(system):
 return [{'task_id':r['task_id'],'rep':r['rep'],'success':int(r['outcome']['oracle_pass'])} for r in rows
         if r['exp_id']=='g2' and r['system']==system and r['fault_rate']==.25]
value=paired_bootstrap(select('TF'),select('E0'),'success')
assert value['tasks']==3 and value['runs_per_condition']==3
try: mcnemar_majority(select('TF'),select('E0'),'success')
except ValueError: pass
else: raise AssertionError('A one-repetition pilot must not pass the three-rep significance prerequisite')
''', encoding="utf-8")
    result = subprocess.run([sys.executable, str(script), str(integrated), str(tmp_path / "primary/runs.jsonl"),
                             str(tmp_path / "rebuilt-tables")], cwd=ROOT, env=env, capture_output=True, text=True, timeout=120)
    assert result.returncode == 0, result.stdout + result.stderr
