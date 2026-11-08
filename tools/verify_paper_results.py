"""Verify final paper tables from raw observations; no models or inference."""
import csv
import hashlib
import json
from collections import defaultdict
from pathlib import Path
from statistics import mean, stdev

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'submission/evidence'
FOLDERS = {
    '4B': ['heldout420_20261107','heldout_rep1_20261108','heldout_rep2_20261108'],
    '8B': ['heldout_8b_20261108','heldout_8b_rep1_20261108','heldout_8b_rep2_20261108'],
}


def main():
    sources, raw, counts, checks = {}, {}, {}, {}
    def read(relative):
        p=ROOT/relative
        sources[relative]=hashlib.sha256(p.read_bytes()).hexdigest()
        return [json.loads(s) for s in p.read_text(encoding='utf8').splitlines() if s.strip()]
    for model,folders in FOLDERS.items():
        for rep,folder in enumerate(folders):
            for stage in ('g1','g2','abl','g3'):
                physical='g2x' if model=='8B' and stage=='g2' else stage
                rows=read(f'results/{folder}/{physical}/runs.jsonl')
                assert {r['rep'] for r in rows}=={rep}
                assert len(rows)=={'g1':105,'g2':150,'abl':30,'g3':75}[stage]
                raw[model,rep,stage]=rows
                groups=defaultdict(list)
                for r in rows:
                    cap=r['condition']['budgets']['repair_calls'] if stage=='g3' else None
                    groups[r['system'],r['fault_rate'],cap].append(r)
                for (system,rate,cap),rs in groups.items():
                    assert len(rs)==15
                    counts[model,rep,stage,system,rate,cap]=sum(r['outcome']['oracle_pass'] for r in rs)
    # Two changed binary outcomes, rather than changes in entire record metadata.
    peer={(r['task_id'],r['system']):r for r in raw['4B',1,'g1']}
    checks['4b_rep0_rep1_correctness_changes']=sum(r['outcome']['oracle_pass'] != peer[r['task_id'],r['system']]['outcome']['oracle_pass'] for r in raw['4B',0,'g1'])
    assert checks['4b_rep0_rep1_correctness_changes']==2
    # Headline full-60 counts: combine disjoint subsets at repetition zero only.
    full={}
    for model,folder in [('4B','heldout_rest45_4b_20261108'),('8B','heldout_rest45_8b_20261108')]:
        for stage in ('g1','g2','abl','g3'):
            base=raw[model,0,stage]
            physical='g2x' if model=='8B' and stage=='g2' else stage
            rest=read(f'results/{folder}/{physical}/runs.jsonl')
            assert not {r['task_id'] for r in base}&{r['task_id'] for r in rest}
            groups=defaultdict(list)
            for r in base+rest:
                groups[r['system'],r['fault_rate'],r['condition']['budgets']['repair_calls'] if stage=='g3' else None].append(r)
            for key,rs in groups.items():
                assert len(rs)==60 and len({r['task_id'] for r in rs})==60
                full[model,stage,*key]=sum(r['outcome']['oracle_pass'] for r in rs)
    assert [full[m,'g1','G1-B-dag',0,None] for m in ('4B','8B')]==[20,27]
    assert [full[m,'g2','TF',0,None] for m in ('4B','8B')]==[4,0]
    manual60=read('results/heldout420_20261107/base/runs.jsonl')+read('results/heldout_rest45_4b_20261108/base/runs.jsonl')
    for system,rate,expected in [('M0',0,54),('M1',0,54),('M0',.25,17),('M1',.25,25)]:
        selected=[r for r in manual60 if r['rep']==0 and r['system']==system and r['fault_rate']==rate]
        assert len(selected)==60 and len({r['task_id'] for r in selected})==60
        assert sum(r['oracle']['passed'] for r in selected)==expected
    # Native manual/R-L files include cumulative repetitions; filter explicitly.
    for rep,folder in enumerate(FOLDERS['4B']):
        rs=read(f'results/{folder}/base/runs.jsonl')
        for system in ('M0','M1'):
            for rate in (0,.25):
                selected=[r for r in rs if r['rep']==rep and r['system']==system and r['fault_rate']==rate]
                assert len(selected)==15
                counts['manual',rep,'base',system,rate,None]=sum(r['oracle']['passed'] for r in selected)
    rl=read('results/heldout_rl_reps_20261108/rl/runs.jsonl')
    for rep in range(3):
        for rate in (0,.25):
            selected=[r for r in rl if r['rep']==rep and r['fault_rate']==rate]
            assert len(selected)==15
            counts['4B',rep,'base','R-L',rate,None]=sum(r['oracle']['passed'] for r in selected)
    groups=defaultdict(dict)
    for (model,rep,stage,system,rate,cap),correct in counts.items():
        groups[model,stage,system,rate,cap][rep]=correct
    statistics=[]
    for (model,stage,system,rate,cap),values in sorted(groups.items(),key=str):
        assert set(values)=={0,1,2}
        v=[values[i] for i in range(3)]
        statistics.append(dict(model=model,stage=stage,system=system,fault_rate=rate,repair_cap=cap,
            rep0=v[0],rep1=v[1],rep2=v[2],denominator=15,mean_correct=mean(v),sample_sd_correct=stdev(v),
            mean_percent=mean(v)*100/15,sample_sd_percentage_points=stdev(v)*100/15))
    OUT.mkdir(exist_ok=True,parents=True)
    with (OUT/'repetition_statistics.csv').open('w',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(statistics[0]));w.writeheader();w.writerows(statistics)
    x1={}
    efficiency=[]
    for m in ('4b','8b'):
        rows=read(f'results/x1_exec_recovery_{m}_20261108/runs.jsonl')
        assert len(rows)=={'4b':700,'8b':945}[m]
        cells={(r['task_id'],r['spec_sha256'],r['fault_rate'],r['fault_rep'],r['policy']):r for r in rows}
        assert len(cells)==len(rows)
        extras={}
        for policy in ('E3','TF'):
            extra=[r for k,r in cells.items() if r['policy']==policy and r['fault_rate'] in (.25,.5)
                   and r['oracle_pass'] and not cells[(*k[:-1],'E1')]['oracle_pass']]
            extras[policy]={'extra_success_cells':len(extra),'with_installed_patch':sum(any(d['decision']=='patch' and d.get('installed') for d in r['recovery_decisions']) for r in extra)}
        x1[m]=extras
        with (ROOT/'results/x1_summary_20261108/summary.csv').open() as f:
            for summary in csv.DictReader(f):
                if summary['model']!=m:continue
                rs=[r for r in rows if r['fault_rate']==float(summary['fault_rate']) and r['policy']==summary['policy']]
                assert len(rs)==int(summary['runs']) and sum(r['oracle_pass'] for r in rs)==int(summary['passed'])
                assert sum(r['cost']['llm_calls'] for r in rs)==int(summary['llm_calls'])
                assert sum(r['cost']['tool_calls'] for r in rs)==int(summary['tool_calls'])
                efficiency.append(dict(model=m,rate=float(summary['fault_rate']),policy=summary['policy'],runs=len(rs),
                    passed=sum(r['oracle_pass'] for r in rs),model_calls=sum(r['cost']['llm_calls'] for r in rs),
                    tool_calls=sum(r['cost']['tool_calls'] for r in rs),
                    observed_input_tokens=sum(r['cost'].get('in_tokens') or 0 for r in rs),
                    observed_output_tokens=sum(r['cost'].get('out_tokens') or 0 for r in rs),
                    usage_complete=all(r['cost'].get('usage_complete',False) for r in rs)))
    assert x1['4b']['E3']['extra_success_cells']==4 and x1['4b']['TF']['extra_success_cells']==3
    report={'status':'verified','checks':checks,'x1_vs_fixed_recovery':x1,'full60':[
        dict(model=k[0],stage=k[1],system=k[2],fault_rate=k[3],repair_cap=k[4],correct=v) for k,v in full.items()],
        'sources_sha256':sources,'note':'All attempts retained; mean/sample SD over 3 repetitions on the same 15 tasks; not independent generalization evidence. Manual cumulative rows and duplicated R-L source rows not pooled.'}
    (OUT/'paper_number_verification.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
    with (OUT/'x1_efficiency.csv').open('w',encoding='utf8',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(efficiency[0]));writer.writeheader();writer.writerows(efficiency)
    print('Verified raw three-repeat, full-60 and X1 table counts; wrote',len(statistics),'mean/sample-SD conditions')


if __name__=='__main__':
    main()
