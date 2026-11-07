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
    diagrams = [item.value for item in app.markdown if item.value.startswith("````mermaid\n")]
    assert len(diagrams) == 2 and all("stateDiagram-v2" in item for item in diagrams)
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


def _row(run_id="first"):
    spec = json.loads(Path("typedflow/baselines/manual/crm_order_count.json").read_text())
    return {"run_id": run_id, "spec_versions": [{"version": 0, "spec": spec}],
            "cost": {"in_tokens": 10}, "trace": [{"step": 1}], "outcome": {"terminal": "success"}}


def _upload(app, name, content):
    app.file_uploader[0].set_value((name, content, "application/json")).run()
    return app


def test_upload_single_json_and_multi_run_jsonl_without_any_model_or_network_call():
    from unittest import mock

    with mock.patch("typedflow.llm.ollama.OllamaAdapter.complete", side_effect=AssertionError("model call")), \
            mock.patch("urllib.request.urlopen", side_effect=AssertionError("network call")):
        app = AppTest.from_file(APP, default_timeout=30).run()
        _upload(app, "one.json", json.dumps(_row()).encode())
        assert not app.exception and not app.error
        assert len(app.get("graphviz_chart")) == 1 and "stateDiagram-v2" in app.code[0].value

        jsonl = "\n".join(json.dumps(_row(f"run{i}")) for i in range(3)).encode()
        app = AppTest.from_file(APP, default_timeout=30).run()
        _upload(app, "runs.jsonl", jsonl)
        assert not app.exception and not app.error
        assert [o for o in app.selectbox[0].options] == ["1: run0", "2: run1", "3: run2"]
        app.selectbox[0].select(2).run()
        assert any("run2" in caption.value for caption in app.caption)


def test_upload_takes_priority_over_the_path_and_utf8_bom_is_accepted():
    app = AppTest.from_file(APP, default_timeout=30).run()
    app.text_input[0].input("does/not/exist.json").run()
    assert app.error  # the bad path alone is an error
    _upload(app, "bom.json", b"\xef\xbb\xbf" + json.dumps(_row("bom")).encode())
    assert not app.error and not app.exception
    assert any("bom" in caption.value for caption in app.caption)


def test_upload_empty_malformed_binary_and_wrongly_shaped_files_show_errors_not_crashes():
    cases = {
        "empty.json": b"",
        "blank.jsonl": b"  \n \n",
        "malformed.json": b"{bad",
        "binary.json": b"\xff\xfe\x00\x01\x02garbage",
        "array.json": b"[1, 2, 3]",
        "norun.json": b'{"hello": "world"}',
        "badline.jsonl": json.dumps(_row()).encode() + b"\n{oops\n",
    }
    for name, content in cases.items():
        app = AppTest.from_file(APP, default_timeout=30).run()
        _upload(app, name, content)
        assert not app.exception, name
        assert app.error and "Cannot load recording" in app.error[0].value, name


def test_current_recovery_wrappers_and_long_diffs_remain_inert():
    from unittest.mock import patch
    original = json.loads(Path('results/recovery_acceptance_preparation_20261107/drift-approved.json').read_text())
    approved = json.loads(Path('results/phase7_demo/approved.json').read_text())
    approved['spec_versions'][1]['diff_from_prev'].append({'note':'<script>bad()</script>' + 'x'*20000})
    with patch('typedflow.llm.ollama.OllamaAdapter.complete', side_effect=AssertionError('Model invoked')), \
            patch('urllib.request.urlopen', side_effect=AssertionError('Network invoked')):
        app = AppTest.from_file(APP, default_timeout=30).run()
        _upload(app, 'current.jsonl', (json.dumps(original)+'\n'+json.dumps(approved)).encode())
        assert not app.error and not app.exception
        assert any('Acceptance check: not passed' in c.value for c in app.caption)
        assert any('Offline replay' in c.value for c in app.caption)
        app.selectbox[0].select(1).run()
        assert len(app.get('graphviz_chart')) == 2 and not app.exception
