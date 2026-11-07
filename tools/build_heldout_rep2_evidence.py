"""Summarise held-out repetition 1 and the held-out R-L baseline into submission/evidence CSVs (CPU only)."""
import csv, json, sys
from collections import defaultdict
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'submission/evidence'


def rows(path):
    return [json.loads(s) for s in path.read_text(encoding='utf-8').splitlines() if s.strip()]


def summarize(records, split_label):
    groups = defaultdict(lambda: dict(attempted=0, correct=0, invalid=0, faulted_observations=0, recovery_decisions=0))
    for r in records:
        system = r.get('system') or r['condition']['system']
        cap = ''
        if 'condition' in r and isinstance(r['condition'], dict):
            cap = (r['condition'].get('budgets') or {}).get('repair_calls', '')
        passed = r['outcome']['oracle_pass'] if 'outcome' in r and 'oracle_pass' in r['outcome'] else r['oracle']['passed']
        g = groups[(split_label, system, r['fault_rate'], cap)]
        g['attempted'] += 1; g['correct'] += bool(passed); g['invalid'] += (not r['experiment_valid'])
        g['faulted_observations'] += bool(r['faults_realised'])
        g['recovery_decisions'] += len(r.get('recovery_decisions') or [])
    return [dict(stage=k[0], system=k[1], fault_rate=k[2], repair_cap=k[3], **v) for k, v in sorted(groups.items(), key=str)]


def write(name, table):
    with (OUT / name).open('w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(table[0])); w.writeheader(); w.writerows(table)


rep1 = ROOT / 'results/heldout_rep2_20261108'
table = []
for stage in ('g1', 'g2', 'abl', 'g3'):
    r = rows(rep1 / stage / 'runs.jsonl')
    assert {x['rep'] for x in r} == {2}
    table += summarize(r, stage)
base = [x for x in rows(rep1 / 'base/runs.jsonl') if x['rep'] == 2 and x['system'] in ('M0', 'M1')]
assert len(base) == 60
table += summarize(base, 'base')
assert sum(t['attempted'] for t in table) == 420
write('heldout_rep2.csv', table)
rlr = [x for x in rows(ROOT / 'results/heldout_rl_reps_20261108/rl/runs.jsonl')]
assert len(rlr) == 90
for rep in (0, 1, 2):
    write(f'heldout_rl_rep{rep}.csv', summarize([x for x in rlr if x['rep'] == rep], f'rl_rep{rep}'))
print('wrote heldout_rep2.csv (420 obs) and heldout_rl_rep{0,1,2}.csv (30 obs each)')
