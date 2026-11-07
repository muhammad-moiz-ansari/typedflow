"""Synthetic report contracts; no inference, runtime, caches or held-out data."""
from copy import deepcopy
import json
from pathlib import Path

import pytest

from typedflow.eval.gaps import build_gap_reports, compare, reusable
from typedflow.eval.tables import main
from typedflow.experiments.conditions import conditions, fingerprint


def fixture(tasks=3):
    source = [json.loads(line) for line in Path('results/phase6_stubbed_dev_20261105/g2/runs.jsonl').read_text().splitlines()]
    base = next(r for r in source if r['system']=='TF' and r['fault_rate']==.25)
    result=[]
    selected = [c for c in conditions('g2','qwen35',rates=[.25]) if c.system in {'TF','E0','E3'}]
    selected += [c for c in conditions('g3','qwen35') if c.budgets.repair_calls!=2]
    selected += conditions('abl','qwen35')
    for condition in selected:
        for task in range(tasks):
            for rep in range(3):
                row=deepcopy(base)
                row.update(exp_id=condition.exp_id,system=condition.system,rep=rep,task_id=f'synthetic-{task}',
                    evidence_kind='synthetic_fixture',split='dev',domain=('crm','product','scheduling')[task%3],
                    difficulty=('easy','medium','hard')[task%3],requires_branch=bool(task%2),feasible=True,
                    provenance={'git_sha':'synthetic-not-a-commit','sherpa_sha':'synthetic-not-a-pin',
                                'source_sha256':'a'*64,'git_dirty':False},task_sha256=fingerprint(['synthetic',task]))
                row['condition']={**condition.effective(row['model_profile'],'synthetic_fixture'),
                                  'source_version':fingerprint(row['provenance'])}
                row['condition_id']=condition.exp_id+'-'+fingerprint(row['condition'])[:24]
                row['run_id']=fingerprint([row['condition_id'],row['task_sha256'],rep,row['provenance']])[:32]
                row['initial_plan_id']=fingerprint(['synthetic-plan',task,rep])
                row['decoding_seed']=row['model_profile']['seed_base']+rep
                row['faults_realised']=[{'class':'schema_drift','tool':'list_orders','k':1,'recoverable':True}]
                row['faults_rejected']=[]
                row['recoverable']=True
                row['outcome'].update(oracle_pass=condition.system!='E0',terminal='success',runtime_failure=False)
                row['recovery_decisions']=[]
                row['trace']=[]
                calls=1 if condition.budgets.repair_calls else 0
                tokens=(80 if condition.system!='E3' else 100) if calls else 0
                messages=[{'role':'user','content':'Synthetic accounting fixture; no provider request'}]
                row['llm_calls']=[{'purpose':'repair','rep':rep,'messages':messages,
                    'messages_sha256':fingerprint(messages),'in_tokens':tokens,'out_tokens':0,
                    'cache_hit':True,'error':None}] if calls else []
                row['cost'].update(in_tokens=tokens,out_tokens=0,inference_in_tokens=0,inference_out_tokens=0,
                    usage_complete=True,repair_calls=calls,recovery_tokens=tokens,
                    tool_calls=4 if condition.system!='E3' else 5,llm_calls_by_purpose={'repair':calls},llm_calls=calls,
                    limits=row['condition']['budgets'])
                result.append(row)
    return result


def sides(rows, control='E0'):
    return tuple([r for r in rows if r['exp_id']=='g2' and r['system']==system] for system in ('TF',control))


def test_synthetic_reports_and_cli(tmp_path):
    rows=fixture()
    report=build_gap_reports(rows,tmp_path/'report',evidence='synthetic',plots=False)
    assert report['status']=='complete' and not report['formal_conclusions_allowed']
    comparisons=json.loads((tmp_path/'report/comparisons.json').read_text())
    assert comparisons['H2']['criteria_met'] and comparisons['H3']['criteria_met']
    assert comparisons['H2']['success_difference']['resamples']==10000
    assert comparisons['H3']['success_difference']['seed']==4015
    assert (tmp_path/'report/recovery-by-class.csv').exists()
    assert 'schema_drift' in (tmp_path/'report/recovery-by-class.csv').read_text()
    assert 'requires_branch' in (tmp_path/'report/breakdowns.csv').read_text()
    import csv
    sweep=list(csv.DictReader((tmp_path/'report/budget-sweep.csv').open()))
    assert {int(r['repair_call_cap']) for r in sweep}=={0,1,2,4,10}
    assert next(r for r in sweep if r['repair_call_cap']=='2')['reused_from_condition']
    path=tmp_path/'synthetic.jsonl'
    path.write_text('\n'.join(json.dumps(row) for row in rows))
    assert main(['--runs',str(path),'--out-dir',str(tmp_path/'cli'),'--gap-analysis','--evidence','synthetic','--no-plots'])==0
    with pytest.raises(FileExistsError):
        build_gap_reports(rows,tmp_path/'report',plots=False)


@pytest.mark.parametrize('change', ['invalid','duplicate','profile','budget','source','track','split','unknown'])
def test_invalid_observations_never_silently_disappear(tmp_path,change):
    rows=fixture()
    if change=='invalid': rows[0]['experiment_valid']=False
    if change=='duplicate': rows.append(deepcopy(rows[0]))
    if change=='profile': rows[0]['model_profile']['num_ctx']+=1
    if change=='budget': rows[0]['cost']['limits']['tool_calls']+=1
    if change=='source': rows[0]['provenance']['source_sha256']='b'*64
    if change=='track': rows[0]['exp_id']='track-a'
    if change=='split': rows[0]['split']='test'
    if change=='unknown': rows[0]['cost']['usage_complete']=False
    with pytest.raises(ValueError): build_gap_reports(rows,tmp_path/change,plots=False)
    manifest=json.loads((tmp_path/change/'manifest.json').read_text())
    assert manifest['rows']==len(rows) and manifest['status']=='blocked'
    assert not (tmp_path/change/'comparisons.json').exists()
    assert (tmp_path/change/'audit.json').exists()


def test_no_statistical_inference_for_one_rep_or_unpaired_inputs(tmp_path):
    rows=[r for r in fixture() if r['rep']==0]
    build_gap_reports(rows,tmp_path/'one',evidence='synthetic',plots=False)
    values=json.loads((tmp_path/'one/comparisons.json').read_text())
    assert values['H2']['status']=='not_assessed' and 'repetitions' in values['H2']['reason']
    a,b=sides(fixture())
    b[0]['task_sha256']='mismatch'
    with pytest.raises(ValueError,match='task_sha256'): compare(a,b,'H2')
    b[0]['task_sha256']=a[0]['task_sha256']
    b.pop()
    with pytest.raises(ValueError): compare(a,b,'H2')


def test_declared_threshold_boundaries():
    a,b=sides(fixture(20))
    for i,row in enumerate(a):
        row['outcome']['oracle_pass']=i<9
        row['faults_realised']=row['faults_realised'] if i<18 else []
        row['recoverable']=True if i<18 else None
    value=compare(a,b,'H2')
    assert value['success_difference_pp']==pytest.approx(15)
    assert value['recovery_rate']==.5 and value['criteria_met']
    a[8]['outcome']['oracle_pass']=False
    assert not compare(a,b,'H2')['criteria_met']
    a,b=sides(fixture(20),'E3')
    for i,row in enumerate(a): row['outcome']['oracle_pass']=i<57
    assert compare(a,b,'H3')['criteria_met']
    a[56]['outcome']['oracle_pass']=False
    assert not compare(a,b,'H3')['criteria_met']


def test_missing_recovery_not_presented_as_measured_zero(tmp_path):
    rows=fixture()
    for row in rows:
        row['faults_realised']=[]
        row['recoverable']=None
        row['cost'].update(repair_calls=0,recovery_tokens=0)
    build_gap_reports(rows,tmp_path/'none',evidence='synthetic',plots=False)
    summary=json.loads((tmp_path/'none/gap-summary.json').read_text())
    assert all(r['mean_tokens_when_model_recovery_called'] is None for r in summary.values())
    assert (tmp_path/'none/cost-frontier.csv').read_text()==''
    assert compare(*sides(rows,'E3'),'H3')['criteria_met'] is None


def test_cap_two_reuse_and_cap_ten_mismatch():
    rows=fixture()
    tf=next(r for r in rows if r['system']=='TF' and r['exp_id']=='g2')
    same=deepcopy(tf); same['exp_id']='g3'
    assert reusable(tf,same)
    e3=next(r for r in rows if r['system']=='E3')
    tf10=next(r for r in rows if r['exp_id']=='g3' and r['condition']['budgets']['repair_calls']==10)
    assert not reusable(tf10,e3)
    left,right=sides(rows,'E3')
    left[0]['condition']['budgets']['repair_calls']=10
    with pytest.raises(ValueError,match='budget'): compare(left,right,'H3')


def test_frozen_claim_requires_reviewed_complete_evidence(tmp_path):
    with pytest.raises(ValueError):
        build_gap_reports(fixture(),tmp_path/'frozen',evidence='frozen',plots=False)
    rows=fixture()
    approved={'approved':True,'complete_grid':True,'task_sha256':{},
              'condition_ids':list({r['condition_id'] for r in rows})}
    with pytest.raises(ValueError,match='coverage|60-task'):
        build_gap_reports(rows,tmp_path/'incomplete',evidence='frozen',frozen=approved,plots=False)


def test_actual_negative_dev_pilot_retains_all_rows(tmp_path):
    rows=[json.loads(line) for line in Path('results/devbatch_20261106/g2-qwen35/runs.jsonl').read_text().splitlines()]
    try:
        report=build_gap_reports(rows,tmp_path/'dev',plots=False)
    except ValueError:
        report=json.loads((tmp_path/'dev/manifest.json').read_text())
        assert (tmp_path/'dev/audit.json').exists()
    assert report['rows']==len(rows) and not report['formal_conclusions_allowed']
