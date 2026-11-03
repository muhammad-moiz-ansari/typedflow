"""Manual product TFSMs validate and match independent reference answers."""
import json
from pathlib import Path
import pytest
from typedflow.catalog import load_domains
from typedflow.tasks.product_builder import build_all
from typedflow.baselines.manual.build_product import spec_for
from typedflow.validator.tfsm import validate
from typedflow.validator.types import json_type
from tests.helpers.mini_exec import run,compare

TASKS=build_all()
C=load_domains()


@pytest.mark.parametrize('task',TASKS,ids=lambda t:t['task_id'])
def test_manual_product(task):
    s=json.loads(Path(f"typedflow/baselines/manual/product_{task['template']}.json").read_text())
    assert s==spec_for(task['template'],task['inputs'])
    report=validate(s,task)
    if not task['feasible']:
        assert 'V041' in report.codes
        abstention={'spec_version':'tfsm/1','inputs':{k:{'type':json_type(v)} for k,v in task['inputs'].items()},
                    'initial':'start','states':[{'name':'start'},{'name':'stop','terminal':'abstained'}],
                    'transitions':[{'id':'quit','trigger':'quit','source':'start','dest':'stop'}],
                    'output':{'ref':'unused'}}
        assert validate(abstention,task).valid
        assert run(abstention,task['inputs'],C)==('abstained',None)
        return
    assert report.valid,[i.render() for i in report.errors]
    terminal,actual=run(s,task['inputs'],C)
    assert terminal=='success'
    assert compare(task['expected']['value'],actual,task['compare'])
