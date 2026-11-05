"""Grid runner: resumable appends, id stability, offline-by-default safety."""
import json
from pathlib import Path
from unittest.mock import patch

import pytest

pytest.importorskip("sherpa_ai", reason="Requires pinned Sherpa optional dependency")

from typedflow.catalog import load_domains
from typedflow.eval import run as grid
from typedflow.eval.oracle import evaluate
from typedflow.eval.tables import build_tables
from typedflow.experiments.pilot import ManualFixtureTransport, open_cache
from typedflow.llm.ollama import OllamaAdapter
from typedflow.llm.profiles import load_profile
from typedflow.tasks.build_tasks import build_domains

ROOT = Path(__file__).resolve().parents[1]


def make_adapter(tmp_path, tasks):
    from typedflow.experiments.moiz import MoizSystems
    profile = load_profile(ROOT / "configs/models.yaml", "qwen35")
    fixtures = {t["objective"]: json.loads((ROOT / "typedflow/baselines/manual" / f"{t['domain']}_{t['template']}.json").read_text())
                for t in tasks}
    transport = ManualFixtureTransport(profile, fixtures)
    cache = open_cache(tmp_path / "c.sqlite", {"evidence_kind": "stubbed_dev_pilot", "profile_sha256": "x", "fixture_sha256": "y"})
    llm = OllamaAdapter(profile, cache=cache, transport=transport)
    prov = {"git_sha": "t", "sherpa_sha": "s", "source_sha256": "a", "sherpa_source_sha256": "b"}
    return MoizSystems(llm, profile.model_dump(), "qwen35", load_domains(("common", "crm")), evaluate, prov), transport


def test_grid_resumes_without_duplicating_or_rerunning(tmp_path):
    tasks = [t for t in build_domains(["crm"])["crm"] if t["split"] == "dev"][:1]  # stub B0 only fakes linear plans
    adapter, transport = make_adapter(tmp_path, tasks)
    selected = grid.select_conditions("g2", "qwen35", rates=(0,))
    out = tmp_path / "out"
    first = grid.run_grid(adapter, tasks, selected, out, [0, 1], build_tables)
    assert first["status"] == "complete" and first["runs"] == len(tasks) * len(selected) * 2 == first["new_runs"]
    calls = transport.chat_calls
    again = grid.run_grid(adapter, tasks, selected, out, [0, 1], build_tables)
    assert again["new_runs"] == 0 and again["resumed_runs"] == first["runs"] and transport.chat_calls == calls
    rows = [json.loads(line) for line in (out / "runs.jsonl").read_text().splitlines()]
    assert len({r["run_id"] for r in rows}) == len(rows) == first["runs"]
    assert all(r["outcome"]["oracle_pass"] for r in rows if r["fault_rate"] == 0)
    # Interrupted run: drop the last row, the rerun regenerates exactly that one.
    lines = (out / "runs.jsonl").read_text().splitlines()
    (out / "runs.jsonl").write_text("\n".join(lines[:-1]) + "\n")
    part = grid.run_grid(adapter, tasks, selected, out, [0, 1], build_tables)
    assert part["new_runs"] == 1 and part["runs"] == first["runs"]


def test_mixed_splits_and_duplicate_conditions_are_rejected(tmp_path):
    built = build_domains(["crm"])["crm"]
    adapter, _ = make_adapter(tmp_path, built[:1])
    mixed = [next(t for t in built if t["split"] == "dev"), next(t for t in built if t["split"] == "test")]
    selected = grid.select_conditions("g2", "qwen35", rates=(0,))
    with pytest.raises(ValueError):
        grid.run_grid(adapter, mixed, selected, tmp_path / "a", [0], build_tables)
    with pytest.raises(ValueError):
        grid.run_grid(adapter, mixed[:1], selected + selected[:1], tmp_path / "b", [0], build_tables)


def test_cli_guards_before_any_model_access(tmp_path, capsys):
    base = ["--exp", "g2", "--cache", str(tmp_path / "c.sqlite"), "--out-dir", str(tmp_path / "o")]
    with pytest.raises(SystemExit):  # test split without the freeze tag
        grid.main([*base, "--split", "test"])
    with pytest.raises(SystemExit):  # g2x must use the secondary profile
        grid.main(["--exp", "g2x", "--model", "qwen35", *base[2:]])
    assert not (tmp_path / "o").exists()
