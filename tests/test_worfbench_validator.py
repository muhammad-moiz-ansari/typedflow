import json
from pathlib import Path

import pytest

from typedflow.validator.worfbench import tool_names, validate


GOOD = "Node:\n1: lookup item\n2. summarise item\nEdges: (START,1) (1,2) (2,END)"


@pytest.mark.parametrize("text,code", [
    ("bad", "W001"), ("Node:\nEdges:(START,END)", "W002"),
    (GOOD.replace("(1,2)", "(1,8)"), "W003"),
    (GOOD + " (2,1)", "W004"),
    (GOOD.replace("(1,2)", "(1,END)"), "W005"),
    (GOOD.replace("2. summarise", "2. invent"), "W006"),
])
def test_each_structural_failure(text, code):
    assert code in {issue.code for issue in validate(text, allowed_tools=["lookup", "summarise"])}


def test_valid_graph_and_exact_tool_name():
    assert validate(GOOD) == []
    assert validate(GOOD, allowed_tools=["lookup", "summarise"]) == []
    assert validate(GOOD, allowed_tools=["look", "summarise"])[0].code == "W006"
    assert validate(GOOD.replace("2. summarise", "1. summarise"))[0].code == "W001"
    with pytest.raises(ValueError):
        validate(GOOD, allowed_tools=[])


def test_frozen_function_calling_tool_lists_all_extract_without_answers():
    path = Path(__file__).resolve().parents[1] / "typedflow-baseline/data/worfbench/evaluation_tasks.jsonl"
    tasks = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    tools = [tool_names(task) for task in tasks if task["family"] == "function_calling"]
    assert len(tools) == 50
    assert all(names for names in tools)
