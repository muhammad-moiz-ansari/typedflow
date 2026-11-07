"""Recorded inspection has no model/runtime dependency."""
import json
from pathlib import Path
import runpy
import sys
from types import SimpleNamespace

import pytest

from typedflow.cli import main
from typedflow.inspection import graphviz, load_records, mermaid, normalize_record, select_record


def test_record_formats_and_selection(tmp_path, capsys):
    raw = {"terminal": "abstained", "spec_versions": [], "trace": []}
    wrapped = load_records(json.dumps({"evidence_type": "old", "result": raw}))[0]
    assert wrapped["outcome"]["terminal"] == "abstained"
    assert wrapped["cost"] == {} and wrapped["failures"] == []
    path = tmp_path / "runs.jsonl"
    path.write_text('\n'.join(json.dumps(dict(raw, run_id=run_id)) for run_id in ("a", "b")))
    rows = load_records(path)
    assert select_record(rows, "b")["run_id"] == "b"
    assert main(["inspect", str(path), "--run", "b"]) == 0
    text = capsys.readouterr().out
    assert "No workflow versions" in text and "Final outcome" in text
    assert main(["inspect", str(path)]) == 2
    assert "Multiple runs" in capsys.readouterr().err
    with pytest.raises(ValueError):
        select_record(rows, "absent")
    with pytest.raises(ValueError):
        select_record([rows[0], rows[0]], "a")


def test_current_acceptance_and_diagnosis_wrappers_are_read_only():
    for path in (Path('results/recovery_acceptance_preparation_20261107/drift-approved.json'),
                 Path('results/recovery_diagnosis_20261107/diagnosis.json')):
        original = json.loads(path.read_text())
        before = json.dumps(original, sort_keys=True)
        row = normalize_record(original)
        assert row['outcome']['terminal'] == 'abstained'
        assert row['outcome']['final_output'] is None
        assert row['spec_versions'] and row['cost']['recovery_preflights']
        assert before == json.dumps(original, sort_keys=True)
    assert row['evidence_kind'] == 'offline_recorded_failure_diagnosis'
    with pytest.raises(ValueError, match='runtime object'):
        normalize_record({'runtime': []})


@pytest.mark.parametrize("text", ["", "{bad", "[]", "null", "{}", '{"trace":{}}',
                                     '{"trace":[2]}', '{"outcome":[]}', '{"cost":[],"trace":[]}',
                                     '{"spec_versions":[{}]}'])
def test_malformed_recordings(text):
    with pytest.raises(ValueError):
        load_records(text)


def test_line_error_and_missing_file(tmp_path, capsys):
    with pytest.raises(ValueError, match="line 2"):
        load_records('{"trace":[]}\n{bad')
    assert main(["inspect", str(tmp_path / "absent")]) == 2
    assert "typedflow:" in capsys.readouterr().err


def test_diagram_labels_and_dag():
    name = 'bad"\nstate injected <script>'
    spec = {"initial": name, "states": [{"name": name}, {"name": "done", "terminal": "success"}],
            "transitions": [{"id": "t", "source": name, "dest": "done", "guard": {"const": True}}]}
    diagram = mermaid(spec)
    assert "stateDiagram-v2" in diagram and "[*] --> s0" in diagram
    assert '<script>' not in diagram and 'bad"\n' not in diagram
    assert "[guard]" in diagram and "digraph workflow" in graphviz(spec)
    dag = {"spec_version": "tfdag/1", "nodes": [{"id": "a", "tool": "one"},
           {"id": "b", "tool": "two", "deps": ["a"]}]}
    assert "n0 --> n1" in mermaid(dag) and '"a" -> "b"' in graphviz(dag)


class FakeUI:
    """Exercise the optional UI presentation without requiring Streamlit installed."""
    def __init__(self):
        self.events = []
    def __getattr__(self, name):
        def emit(*args, **kwargs):
            self.events.append((name, args))
            return self
        return emit
    def __enter__(self):
        return self
    def __exit__(self, *args):
        pass
    def columns(self, count):
        return [self] * count
    def text_input(self, *args):
        return self.path
    def file_uploader(self, *args, **kwargs):
        return None
    def selectbox(self, *args, **kwargs):
        return 0


def test_optional_inspector_sections_and_errors(tmp_path, monkeypatch):
    module = runpy.run_path("app/inspector.py", run_name="inspector_test")
    ui = FakeUI()
    spec = json.loads(Path("typedflow/baselines/manual/crm_order_count.json").read_text())
    row = {"spec_versions": [{"spec": spec}, {"spec": spec}], "trace": [{"step": 1}]}
    module["render_record"](ui, row)
    assert sum(name == "graphviz_chart" for name, _ in ui.events) == 2
    assert sum(name == "code" for name, _ in ui.events) == 2
    assert any("Recovery decisions" in str(args) for _, args in ui.events)
    ui.path = str(tmp_path / "missing.json")
    monkeypatch.setitem(sys.modules, "streamlit", ui)
    module["main"]()
    assert any(name == "error" for name, _ in ui.events)
    saved = tmp_path / "saved.json"
    saved.write_text(json.dumps(row))
    ui.path = str(saved)
    module["main"]()
    module["render_record"](ui, {"trace": []})
    assert any("No workflow versions" in str(args) for _, args in ui.events)


def test_existing_phase6_evidence_can_be_loaded():
    rows = load_records(Path("results/phase6_stubbed_dev_20261105/g2/runs.jsonl"))
    assert len(rows) == 30
    assert all(row["spec_versions"] and row["outcome"] for row in rows)
