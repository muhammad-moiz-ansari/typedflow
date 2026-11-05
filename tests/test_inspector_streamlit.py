"""Optional real Streamlit headless checks; install the inspector extra to run."""
import json
from pathlib import Path

import pytest

pytest.importorskip("streamlit", reason="Optional inspector extra is not installed")
from streamlit.testing.v1 import AppTest
APP = Path(__file__).resolve().parents[1] / "app/inspector.py"


def test_streamlit_versions_run_selection_and_usage(tmp_path):
    spec = json.loads(Path("typedflow/baselines/manual/crm_order_count.json").read_text())
    row = {"run_id": "first", "spec_versions": [{"version": 0, "spec": spec}, {"version": 1, "spec": spec}],
           "cost": {"in_tokens": 10}, "trace": [{"step": 1}], "outcome": {"terminal": "success"}}
    path = tmp_path / "runs.jsonl"
    path.write_text(json.dumps(row) + '\n' + json.dumps(dict(row, run_id="second")))
    app = AppTest.from_file(APP, default_timeout=30).run()
    app.text_input[0].input(str(path)).run()
    assert not app.exception and not app.error
    assert len(app.code) == 2 and "stateDiagram-v2" in app.code[0].value
    assert len(app.get("graphviz_chart")) == 2
    app.selectbox[0].select(1).run()
    assert not app.exception and any("second" in caption.value for caption in app.caption)
    assert any("Usage and cost" == title.value for title in app.subheader)


def test_streamlit_missing_malformed_and_partial_recordings(tmp_path):
    app = AppTest.from_file(APP, default_timeout=30).run()
    app.text_input[0].input(str(tmp_path / "absent")).run()
    assert app.error and not app.exception
    path = tmp_path / "record.json"
    path.write_text("{bad")
    app.text_input[0].input(str(path)).run()
    assert app.error and not app.exception
    path.write_text('{"trace":[]}')
    app.run()
    assert not app.error and not app.exception
    assert any("No workflow versions" in info.value for info in app.info)
