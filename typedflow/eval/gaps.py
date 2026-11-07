"""Strict offline Gap 2/3 reports, using the shared audit, metrics and statistics."""
from collections import Counter, defaultdict
import csv
import json
import re
from pathlib import Path
from statistics import mean

from typedflow.eval.audit import audit
from typedflow.eval.metrics import summarise, breakdown
from typedflow.eval.stats import paired_bootstrap, mcnemar_majority
from typedflow.experiments.conditions import Condition, fingerprint, validate_record


def reusable(left, right):
    """Experiment labels may differ; effective behavior/task/source may not."""
    return all(left[key] == right[key] for key in
               ('condition', 'task_sha256', 'rep', 'provenance', 'initial_plan_id'))


def paired_inputs(left, right):
    """Validate one paired comparison before invoking any statistical routine."""
    def index(rows):
        if len({r['condition_id'] for r in rows}) != 1:
            raise ValueError('Select exactly one condition per comparison side')
        result = {}
        for row in rows:
            key = (row['task_id'], row['rep'])
            if key in result:
                raise ValueError('Duplicate task/repetition')
            result[key] = row
        if not result or any({rep for task, rep in result if task == name} != {0, 1, 2}
                             for name, _ in result):
            raise ValueError('Comparison requires repetitions 0, 1, 2 for every task')
        return result
    a, b = index(left), index(right)
    if a.keys() != b.keys():
        raise ValueError('Paired tasks/repetitions differ')
    for key in a:
        for field in ('task_sha256', 'model_profile', 'provenance', 'fault_rate', 'seed',
                      'initial_plan_id', 'domain', 'difficulty', 'requires_branch', 'feasible', 'split', 'representation'):
            if a[key][field] != b[key][field]:
                raise ValueError(f'Paired {field} differs')
        first_spec = lambda row: row['spec_versions'][0].get('spec') if row['spec_versions'] else None
        if first_spec(a[key]) != first_spec(b[key]):
            raise ValueError('Paired first plans differ')
        for field in ('generation_policy', 'fault_schedule', 'include_history', 'static_validation',
                      'cap_zero_policy', 'runtime_schema_enforcement', 'repair_contract_validation'):
            if a[key]['condition'][field] != b[key]['condition'][field]:
                raise ValueError(f'Paired policy differs: {field}')
    return a, b


def compare(left, right, hypothesis):
    """Declared H2/H3 criteria; all statistical outputs are explicit fractions/pp."""
    paired_inputs(left, right)
    if hypothesis not in {'H2','H3'}:
        raise ValueError('Only declared H2/H3 comparisons are supported')
    control = 'E0' if hypothesis == 'H2' else 'E3'
    for records, system, caps in ((left,'TF',dict(repair_calls=2,tool_calls=20,recovery_tokens=4000)),
                                  (right,control,dict(repair_calls=0 if control=='E0' else 10,
                                    tool_calls=20 if control=='E0' else 60,recovery_tokens=4000 if control=='E0' else 40000))):
        if any(r['system']!=system or r['exp_id']!='g2' or r['fault_rate']!=.25
               or r['condition']['budgets']!=caps for r in records):
            raise ValueError('Hypothesis system/rate/budget does not match declared comparison')
    def values(rows, metric):
        return [{'task_id': r['task_id'], 'rep': r['rep'], 'value':
                 int(r['outcome']['oracle_pass']) if metric == 'success' else r['cost'][metric]} for r in rows]
    a, b = values(left, 'success'), values(right, 'success')
    success = paired_bootstrap(a, b, 'value')
    result = {'success_difference': success, 'success_difference_pp': success['difference']*100,
              'majority_mcnemar': mcnemar_majority(a, b, 'value')}
    if hypothesis == 'H2':
        recovery = summarise(left)['recovery_rate']
        result.update(recovery_rate=recovery, gain_threshold_pp=15, recovery_threshold=.5,
                      criteria_met=None if recovery is None else
                      success['difference'] >= .15-1e-12 and recovery >= .5)
    else:
        costs = {}
        observed = any(r['faults_realised'] for r in left) and any(r['faults_realised'] for r in right)
        for metric in ('recovery_tokens', 'tool_calls'):
            reference = mean(r['cost'][metric] for r in right)
            costs[metric] = {'difference_ci': paired_bootstrap(values(left, metric), values(right, metric), 'value'),
                             'relative_reduction': (1-mean(r['cost'][metric] for r in left)/reference)
                             if observed and reference > 0 else None}
        reductions = [v['relative_reduction'] for v in costs.values() if v['relative_reduction'] is not None]
        result.update(costs=costs, success_tolerance_pp=5, cost_reduction_threshold=.2,
                      criteria_met=(abs(success['difference']) <= .05+1e-12
                                    and max(reductions) >= .2-1e-12) if reductions else None)
    return result


def _csv(path, rows):
    if not rows:
        path.write_text('', encoding='utf-8')
        return
    with path.open('w', newline='', encoding='utf-8') as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def build_gap_reports(rows, directory, **settings):
    """Preserve fresh-output semantics and never label partial artifacts complete."""
    directory=Path(directory)
    if directory.exists():
        raise FileExistsError(directory)
    try:
        return _build_gap_reports(rows,directory,**settings)
    except Exception as exc:
        if directory.exists():
            path=directory/'manifest.json'
            manifest=json.loads(path.read_text()) if path.exists() else {'rows':len(rows)}
            if manifest.get('status')!='blocked':
                manifest.update(status='failed',formal_conclusions_allowed=False,reasons=[str(exc)])
                path.write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
        raise


def _build_gap_reports(rows, directory, *, evidence='dev', frozen=None, plots=True, primary='qwen35'):
    """Never filter invalid observations or infer frozen readiness from dev success."""
    directory = Path(directory)
    if evidence not in {'dev', 'synthetic', 'frozen'}:
        raise ValueError('Explicit dev/synthetic/frozen evidence label required')
    directory.mkdir(parents=True, exist_ok=False)
    report = audit(rows)
    reasons = []
    if not rows:
        reasons.append('No input rows')
    if report['errors'] or report['invalid_rows']:
        reasons.append('Audit errors or provider-invalid observations; none dropped')
    if any(r.get('cost',{}).get('usage_complete') is not True for r in rows):
        reasons.append('Incomplete provider usage; unknown counts are not measured zero')
    for row in rows:
        try:
            validate_record(row)
            if row['condition']['evidence_kind'] != row['evidence_kind']:
                raise ValueError('Row and condition evidence kind differ')
            if row['condition'].get('source_version') != fingerprint(row['provenance']):
                raise ValueError('Condition source version differs')
        except (ValueError, KeyError, TypeError) as exc:
            reasons.append(str(exc))
    groups, profiles, observations = defaultdict(list), defaultdict(set), set()
    for row in rows:
        if row.get('exp_id') not in {'g2', 'g2x', 'g3', 'abl'}:
            reasons.append('Gap reports accept executable g2/g2x/g3/abl only; no Track A pooling')
        profiles[row.get('model')].add(fingerprint(row.get('model_profile')))
        key = (fingerprint(row.get('condition')), row.get('task_sha256'), row.get('rep'),
               fingerprint(row.get('provenance')))
        if key in observations:
            reasons.append('Repeated effective observation/replay or duplicated cap-2 reuse; include it once')
        observations.add(key)
        groups[row.get('condition_id')].append(row)
    if any(len(p) != 1 for p in profiles.values()):
        reasons.append('Canonical and diagnostic profiles cannot be pooled under one model key')
    if len({fingerprint(r.get('provenance')) for r in rows}) > 1:
        reasons.append('Mixed source/replay provenance; select one coherent evidence set')
    expected_split = 'test' if evidence == 'frozen' else 'dev'
    if any(r.get('split') != expected_split for r in rows):
        reasons.append(f'{evidence} reporting requires {expected_split} split')
    if evidence == 'frozen':
        if not frozen or frozen.get('approved') is not True or frozen.get('complete_grid') is not True:
            reasons.append('Frozen analysis needs an explicitly approved complete-grid manifest')
        else:
            tasks = frozen.get('task_sha256', {})
            if len(tasks) != 60 or set(groups) != set(frozen.get('condition_ids', [])):
                reasons.append('Frozen task/condition coverage differs from approved grid')
            for group in groups.values():
                if {(r['task_id'], r['rep']) for r in group} != {(task, rep) for task in tasks for rep in range(3)}:
                    reasons.append('Frozen condition lacks the full 60-task, three-repetition grid')
                if Counter(r['domain'] for r in group) != {'crm':60,'product':60,'scheduling':60}:
                    reasons.append('Frozen conditions require 20 tasks per domain, each with three repetitions')
            for row in rows:
                if (row['task_sha256'] != tasks.get(row['task_id'])
                        or row['provenance'] != frozen.get('provenance')
                        or row['model_profile'] != frozen.get('model_profiles', {}).get(row['model'])
                        or row['evidence_kind'] != 'local_model_run' or row['provenance'].get('git_dirty')
                        or any(not re.fullmatch('[0-9a-f]{40}',str(row['provenance'].get(k,'')))
                               for k in ('git_sha','sherpa_sha'))):
                    reasons.append('Frozen source/profile/task/evidence differs from approval')
    manifest = {'evidence': evidence, 'formal_conclusions_allowed': evidence == 'frozen' and not reasons,
                'rows': len(rows), 'input_sha256':fingerprint(rows),
                'status': 'blocked' if reasons else 'complete', 'reasons': sorted(set(reasons)),
                'profiles': {r.get('model'): r.get('model_profile') for r in rows},
                'note': 'Threshold diagnostics do not themselves establish the course gap-resolution classification.'}
    (directory/'audit.json').write_text(json.dumps(report, indent=2)+'\n', encoding='utf-8')
    (directory/'manifest.json').write_text(json.dumps(manifest, indent=2)+'\n', encoding='utf-8')
    if reasons:
        raise ValueError('; '.join(manifest['reasons']))
    summaries, flat, classes, slices = {}, [], [], []
    for condition, group in sorted(groups.items()):
        first, metric = group[0], summarise(group)
        model_calls = [r for r in group if r['cost']['repair_calls'] > 0]
        summaries[condition] = {'condition': first['condition'], 'metrics': metric,
            'model_recovery_observations': len(model_calls),
            'mean_tokens_when_model_recovery_called': mean(r['cost']['recovery_tokens'] for r in model_calls) if model_calls else None,
            'breakdowns': {field: breakdown(group, field) for field in ('domain','difficulty','requires_branch','model')}}
        item = {'condition_id': condition, 'exp_id': first['exp_id'], 'system': first['system'],
                'model': first['model'], 'fault_rate': first['fault_rate'],
                'repair_call_cap': first['condition']['budgets']['repair_calls'],
                'tool_cap': first['condition']['budgets']['tool_calls'],
                'token_cap': first['condition']['budgets']['recovery_tokens'],
                'runs': len(group), 'task_success': metric['task_success'], 'recovery_rate': metric['recovery_rate'],
                'correct_abstention': metric['correct_abstention'], 'false_abstention': metric['false_abstention'],
                'realised_faults': len([f for r in group for f in r['faults_realised']]),
                'recoverable_faulted_runs': sum(bool(r['faults_realised']) and r['recoverable'] is True for r in group),
                'model_recovery_observations': len(model_calls),
                'mean_recovery_tokens': metric['mean_cost']['recovery_tokens'],
                'mean_tool_calls': metric['mean_cost']['tool_calls'],
                'frontier_observed': any(r['faults_realised'] for r in group)}
        flat.append(item)
        for kind, recovery in metric['recovery_by_class'].items():
            classes.append({'condition_id': condition, 'fault_class': kind, 'eligible_runs': recovery['runs'],
                            'recovery_rate': recovery['rate'], 'realised_faults': metric['realised_fault_counts'][kind]})
        for field, values in summaries[condition]['breakdowns'].items():
            for value, stats in values.items():
                slices.append({'condition_id': condition, 'field': field, 'value': value, 'runs': stats['runs'],
                               'task_success': stats['task_success'], 'recovery_rate': stats['recovery_rate']})
    comparisons = {}
    for hypothesis, control in (('H2','E0'), ('H3','E3')):
        selected = {system: [g for g in groups.values() if g[0]['exp_id']=='g2' and g[0]['system']==system
                            and g[0]['model']==primary and g[0]['fault_rate']==.25] for system in ('TF',control)}
        try:
            if any(len(g) != 1 for g in selected.values()):
                raise ValueError('Requires one primary g2 .25 condition for each comparison side')
            comparisons[hypothesis] = {'status':'computed', 'interpretation':evidence,
                                      **compare(selected['TF'][0], selected[control][0], hypothesis)}
        except ValueError as exc:
            comparisons[hypothesis] = {'status':'not_assessed', 'reason':str(exc)}
    if (evidence == 'frozen' and any(r['exp_id']=='g2' and r['model']==primary and r['fault_rate']==.25 for r in rows)
            and any(v['status']!='computed' for v in comparisons.values())):
        manifest.update(status='blocked', formal_conclusions_allowed=False,
                        reasons=['Frozen H2/H3 comparison inputs are incomplete or mismatched'])
        (directory/'manifest.json').write_text(json.dumps(manifest, indent=2)+'\n', encoding='utf-8')
        raise ValueError(manifest['reasons'][0])
    (directory/'gap-summary.json').write_text(json.dumps(summaries, indent=2, allow_nan=False)+'\n', encoding='utf-8')
    (directory/'comparisons.json').write_text(json.dumps(comparisons, indent=2, allow_nan=False)+'\n', encoding='utf-8')
    _csv(directory/'gap-conditions.csv', flat)
    _csv(directory/'recovery-by-class.csv', classes)
    _csv(directory/'breakdowns.csv', slices)
    budget_rows = [dict(row,reused_from_condition=None) for row in flat if row['exp_id']=='g3']
    for model in {row['model'] for row in budget_rows}:
        if any(row['model']==model and row['repair_call_cap']==2 for row in budget_rows):
            continue
        for row in flat:
            if row['exp_id']!='g2' or row['model']!=model or row['system']!='TF' or row['fault_rate']!=.25:
                continue
            original=groups[row['condition_id']][0]
            expected={**Condition('g3','TF',model,.25).effective(original['model_profile'],original['evidence_kind']),
                      'source_version':fingerprint(original['provenance'])}
            if original['condition']==expected:
                budget_rows.append(dict(row,exp_id='g3',reused_from_condition=row['condition_id']))
    _csv(directory/'budget-sweep.csv',budget_rows)
    frontier = [r for r in flat if r['frontier_observed'] and (r['exp_id']=='g3' or r['system'] in {'TF','E3'})]
    for row in frontier:
        row['pareto'] = not any(other['model']==row['model'] and other['fault_rate']==row['fault_rate']
            and other['mean_recovery_tokens']<=row['mean_recovery_tokens'] and other['task_success']>=row['task_success']
            and (other['mean_recovery_tokens']<row['mean_recovery_tokens'] or other['task_success']>row['task_success'])
            for other in frontier)
    _csv(directory/'cost-frontier.csv', frontier)
    if plots:
        try:
            plot_reports(flat, frontier, directory, evidence, budget_rows)
        except Exception as exc:
            manifest.update(status='failed',formal_conclusions_allowed=False,reasons=[str(exc)])
            (directory/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
            raise
    return manifest


def plot_reports(rows, frontier, directory, evidence, budget_rows):
    """Standalone scientific SVG figures, with evidence category on every figure."""
    import matplotlib
    matplotlib.use('Agg')
    from matplotlib import pyplot as plt
    for name, chosen, x, y, xlabel, ylabel in (
        ('success-vs-fault', [r for r in rows if r['exp_id'] in {'g2','g2x'}], 'fault_rate','task_success','Scheduled fault rate','Oracle task success'),
        ('budget-vs-success', budget_rows, 'repair_call_cap','task_success','TF repair-call cap','Oracle task success'),
        ('cost-frontier', frontier, 'mean_recovery_tokens','task_success','Mean recovery tokens (observed fault conditions)','Oracle task success'),
        ('tool-cost-frontier', frontier, 'mean_tool_calls','task_success','Mean tool calls (observed fault conditions)','Oracle task success'),
        ('false-abstention', rows, 'fault_rate','false_abstention','Scheduled fault rate','False abstention')):
        fig, ax = plt.subplots(figsize=(8, 4.5), layout='constrained')
        series = defaultdict(list)
        for row in chosen:
            if row[y] is not None:
                series[(row['model'],row['system'],row['exp_id'],
                        'caps' if name=='budget-vs-success' else row['repair_call_cap'])].append(row)
        for label, group in sorted(series.items()):
            group.sort(key=lambda r:r[x])
            ax.plot([r[x] for r in group], [r[y] for r in group], marker='o', label='/'.join(map(str,label)))
        if not series:
            ax.text(.5,.5,'No eligible observations; not zero-cost recovery', ha='center', transform=ax.transAxes)
        else:
            ax.legend(fontsize=6, loc='best')
        ax.set(xlabel=xlabel, ylabel=ylabel, title=f'{evidence.upper()} evidence — {name} (not pooled with other evidence)', ylim=(-.03,1.03))
        ax.grid(alpha=.2)
        fig.savefig(Path(directory)/(name+'.svg'))
        fig.savefig(Path(directory)/(name+'.png'),dpi=140)
        plt.close(fig)
