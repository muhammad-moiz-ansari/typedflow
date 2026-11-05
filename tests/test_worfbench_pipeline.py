from pathlib import Path
import json

import pytest

from typedflow.eval import worfbench as wb
from typedflow.generator.llm_protocol import LLMResult


DATA = Path(__file__).resolve().parents[1] / "typedflow-baseline/data/worfbench"
GOOD = "Node:\n1: complete task\nEdges:(START,1) (1,END)"


def task():
    return {"id": "fake1", "family": "embodied_planning", "source": "alfworld",
            "input_messages": [{"role": "user", "content": "objective"}],
            "reference_workflow": "secret reference"}


class FakeLLM:
    def __init__(self, texts):
        self.texts, self.calls = iter(texts), []

    def complete(self, messages, purpose, rep=0):
        assert "secret reference" not in json.dumps(messages)
        self.calls.append((messages, purpose, rep))
        return LLMResult(next(self.texts), 10, 5, 100)


def test_frozen_checksum_and_size():
    assert len(wb.load_frozen(DATA)) == 200


@pytest.mark.parametrize("system,texts,calls,valid", [
    ("S0", ["bad"], 1, False), ("S1", ["bad", GOOD], 2, True),
    ("S1", [GOOD], 1, True), ("S1", ["bad", "still bad"], 2, False),
])
def test_s0_s1_attempt_bounds_and_reference_separation(monkeypatch, system, texts, calls, valid):
    monkeypatch.setattr(wb, "official_messages", lambda t, repo: t["input_messages"])
    llm = FakeLLM(texts)
    result = wb.generate(task(), llm, Path("unused"), system=system, rep=2)
    assert len(llm.calls) == calls
    assert result["structurally_valid"] is valid
    assert result["in_tokens"] == 10 * calls


def test_official_export_alignment_and_missing_predictions(tmp_path):
    t = task()
    run = {"task_id": t["id"], "system": "S0", "rep": 0, "workflow": GOOD}
    wb.export_official_inputs([t], [run], tmp_path)
    assert json.loads((tmp_path / "pred.json").read_text())[0]["workflow"] == GOOD
    assert json.loads((tmp_path / "gold.json").read_text())[0]["conversations"][-1]["content"] == t["reference_workflow"]
    with pytest.raises(ValueError):
        wb.export_official_inputs([t], [], tmp_path)
