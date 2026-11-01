import copy
import json
from pathlib import Path

import pytest

from typedflow.validator.tfsm import validate

FIX = Path(__file__).parent / "fixtures"
BASE = json.loads((FIX / "base_pass.json").read_text())


def _mut(fn):
    spec = copy.deepcopy(BASE)
    fn(spec)
    return spec


def _regen():
    """Rebuild fail fixtures on disk: one minimal failing spec per code."""
    cases = {
        "V001": lambda s: s.__setitem__("spec_version", "tfsm/9"),
        "V010": lambda s: s["states"].append({"name": "start"}),
        "V011": lambda s: s.__setitem__("initial", "nowhere"),
        "V012": lambda s: s["transitions"][0].__setitem__("dest", "ghost"),
        "V013": lambda s: s["transitions"].append(
            {"id": "t9", "trigger": "go", "source": "start", "dest": "done"}),
        "V014": lambda s: s["transitions"][1].__setitem__("id", "t1"),
        "V020": lambda s: s["states"][2].pop("terminal"),
        "V021": lambda s: s["transitions"].append(
            {"id": "t9", "trigger": "x", "source": "done", "dest": "start"}),
        "V022": lambda s: s["states"].append({"name": "dead"}),
        "V030": lambda s: s["states"].append({"name": "orphan", "terminal": "failed"}),
        "V031": lambda s: (s["states"].append({"name": "trap"}), s["transitions"].extend([
            {"id": "t8", "trigger": "z", "source": "mid", "dest": "trap",
             "guard": {"ref": "input.x", "op": "exists"}},
            {"id": "t9", "trigger": "z2", "source": "trap", "dest": "trap",
             "guard": {"ref": "input.x", "op": "exists"}}])),
        "V032": lambda s: s["transitions"].append(
            {"id": "t9", "trigger": "loop", "source": "mid", "dest": "start"}),
        "V033": lambda s: s["transitions"].insert(
            1, {"id": "t7", "trigger": "u", "source": "mid", "dest": "done"}),
    }
    for code, fn in cases.items():
        (FIX / f"{code}_fail.json").write_text(json.dumps(_mut(fn), indent=2))


def test_base_passes():
    r = validate(BASE)
    assert r.valid, r.errors


def test_loop_with_guard_and_exit_passes():
    spec = _mut(lambda s: s["transitions"].insert(
        1, {"id": "t7", "trigger": "retry", "source": "mid", "dest": "start",
            "guard": {"ref": "input.x", "op": "exists"}}))
    assert validate(spec).valid


@pytest.mark.parametrize("path", sorted(FIX.glob("V*_fail.json")), ids=lambda p: p.stem)
def test_fail_fixture(path):
    code = path.stem.split("_")[0]
    r = validate(json.loads(path.read_text()))
    assert not r.valid
    assert code in r.codes, (code, [i.render() for i in r.errors])
    assert all(i.hint for i in r.errors)


def test_every_code_has_fixture():
    have = {p.stem.split("_")[0] for p in FIX.glob("V*_fail.json")}
    assert have >= {"V001", "V010", "V011", "V012", "V013", "V014", "V020", "V021",
                    "V022", "V030", "V031", "V032", "V033"}


def test_non_object():
    assert validate([]).codes == {"V001"}


def test_report_render():
    r = validate(_mut(lambda s: s.__setitem__("initial", "nowhere")))
    assert r.errors[0].render().startswith("V011:")
