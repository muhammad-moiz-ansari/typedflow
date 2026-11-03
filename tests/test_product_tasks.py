"""Task counts, deterministic selection, independent answers, and tool-call difficulty."""
from collections import Counter
from jsonschema import Draft202012Validator
from typedflow.catalog import load_domains,store
from typedflow.tasks.product_builder import build_all,TEMPLATES


def test_counts_splits_and_no_test_leakage():
    tasks=build_all()
    assert tasks==build_all() and len(tasks)==25
    assert len({t['task_id'] for t in tasks})==25
    assert Counter(t['split'] for t in tasks)=={'dev':5,'test':20}
    assert sum(not t['feasible'] for t in tasks)==2
    assert all(t['feasible'] for t in tasks if t['split']=='dev')
    assert Counter(m.DIFFICULTY for m in TEMPLATES)=={'easy':1,'medium':2,'hard':2}
    assert sum(m.REQUIRES_BRANCH for m in TEMPLATES)>=2


def test_reference_solvers_outputs_and_difficulty():
    real=load_domains()
    class CountingCatalog:
        def __init__(self):self.calls=0
        def call(self,name,**args):
            self.calls+=1
            return real.call(name,**args)
    by_name={m.NAME:m for m in TEMPLATES}
    for task in build_all():
        m=by_name[task['template']]
        counter=CountingCatalog()
        store.reset()
        result,effects=m.solve(task['inputs'],counter)
        Draft202012Validator(task['output_schema']).validate(result)
        assert effects==[]
        assert {'easy':(2,3),'medium':(4,6),'hard':(7,60)}[m.DIFFICULTY][0]<=counter.calls<= {'easy':(2,3),'medium':(4,6),'hard':(7,60)}[m.DIFFICULTY][1]
        if task['feasible']:
            assert task['expected']=={'type':'answer','value':result}
        else:
            assert task['expected']=={'type':'abstain'}
            assert m.DROP_FOR_INFEASIBLE not in task['allowed_tools']
            assert not set(real.get(m.DROP_FOR_INFEASIBLE).alternates)&set(task['allowed_tools'])
