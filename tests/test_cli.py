import json

from typedflow.cli import main


def test_cli_validate(tmp_path, capsys):
    spec = "typedflow/baselines/manual/crm_refund_eligibility.json"
    task = tmp_path / "t.json"
    line = next(l for l in open("data/tasks/crm/dev.jsonl") if "refund_eligibility_01" in l)
    task.write_text(line)
    assert main(["validate", spec, "--task", str(task)]) == 0
    assert "VALID" in capsys.readouterr().out
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps({"spec_version": "tfsm/1"}))
    assert main(["validate", str(bad)]) == 1
