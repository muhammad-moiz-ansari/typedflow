"""Controlled dev recovery acceptance, separate from generated-plan experiments.

Run under gpu_guard.py. Uses a validated manual CRM plan and searched, recorded
hash schedules; no scripted model replies. Offline repeats use the same cache.
"""
import argparse
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def schedule(task_id, kind):
    from typedflow.runtime.faults import FaultConfig, scheduled_fault
    for rep in range(10000):
        config = FaultConfig(task_id=task_id, rate=.25, rep=rep)
        if (scheduled_fault(config, 'list_orders', 1) == kind
                and all(scheduled_fault(config, tool, k) is None for tool, k in (
                    ('get_customer', 1), ('count_items', 1), ('list_orders', 2), ('list_orders_backup', 1)))):
            return config
    raise ValueError('No isolated schedule found')


def main():
    from typedflow.catalog import load_domains
    from typedflow.eval.oracle import evaluate
    from typedflow.eval.run import collect_provenance
    from typedflow.experiments.model_io import CapturedLLM, logical_totals
    from typedflow.experiments.pilot import open_cache
    from typedflow.llm.ollama import OllamaAdapter
    from typedflow.llm.profiles import load_profile
    from typedflow.repair.budget import BudgetLimits
    from typedflow.repair.controller import RepairController
    from typedflow.runtime.agent import run_workflow
    from typedflow.validator.tfsm import validate

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cache', type=Path, required=True)
    parser.add_argument('--out-dir', type=Path, required=True)
    parser.add_argument('--offline', action='store_true')
    args = parser.parse_args()
    if args.out_dir.exists():
        parser.error('Output directory must be fresh')
    profile = load_profile(ROOT / 'configs/models.yaml', 'qwen35')
    from typedflow.experiments.conditions import fingerprint
    cache = open_cache(args.cache, {'evidence_kind': 'controlled_live_dev_acceptance',
                                   'profile_sha256': fingerprint(profile.model_dump()), 'fixture_sha256': None})
    task = json.loads((ROOT / 'data/tasks/crm/dev.jsonl').read_text().splitlines()[0])
    spec = json.loads((ROOT / f"typedflow/baselines/manual/crm_{task['template']}.json").read_text())
    catalog = load_domains(('common', 'crm'))
    assert validate(spec, task, catalog=catalog).valid
    args.out_dir.mkdir(parents=True)
    provenance = collect_provenance()
    cases = [('retry', 'timeout', True, 2), ('fallback', 'unavailable', True, 2),
             ('drift-approved', 'schema_drift', True, 2),
             ('drift-rejected', 'schema_drift', False, 2),
             ('budget-zero', 'schema_drift', True, 0)]
    summary = []
    for name, kind, approve, cap in cases:
        approvals = []
        def callback(proposal):
            approvals.append({'proposal': proposal, 'approved': approve, 'source': 'scripted_user_choice'})
            return approve
        llm = CapturedLLM(OllamaAdapter(profile, cache=cache, offline=args.offline), profile.model_dump())
        config = schedule(task['task_id'], kind)
        controller = RepairController(llm, approval_callback=callback)
        result = run_workflow(spec, task['inputs'], catalog=catalog, task=task,
                              fault_config=config, recovery_controller=controller,
                              budget_limits=BudgetLimits(cap, 20, 4000))
        oracle = evaluate(task, result.terminal, result.final_output, result.final_store)
        installed = {d['decision'] for d in result.recovery_decisions if d.get('installed')}
        if name in ('retry', 'fallback'):
            accepted = oracle.passed and name in installed
        elif name == 'drift-approved':
            accepted = oracle.passed and bool(approvals) and 'patch' in installed and len(result.spec_versions) > 1
        elif name == 'drift-rejected':
            accepted = (bool(approvals) and result.terminal == 'abstained'
                        and result.final_output is None and len(result.spec_versions) == 1)
        else:
            accepted = (not llm.records and result.end_reason == 'budget_exhausted'
                        and result.final_output is None and len(result.spec_versions) == 1)
        record = {'case': name, 'evidence_kind': 'controlled_live_dev_acceptance',
                  'acceptance_pass': accepted,
                  'initial_plan_source': 'validated_manual_fixture', 'task_id': task['task_id'],
                  'model_profile': profile.model_dump(), 'provenance': provenance,
                  'fault_config': config.to_dict(), 'fault_selection': 'first matching isolated schedule, searched reps 0..9999',
                  'budget': asdict(BudgetLimits(cap, 20, 4000)), 'runtime': asdict(result),
                  'oracle': asdict(oracle), 'approvals': approvals, 'llm_calls': llm.records,
                  'usage': logical_totals(llm.records), 'offline': args.offline,
                  'script_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
        (args.out_dir / f'{name}.json').write_text(json.dumps(record, indent=2, allow_nan=False), encoding='utf-8')
        summary.append({'case': name, 'oracle_pass': oracle.passed, 'terminal': result.terminal,
                        'acceptance_pass': accepted,
                        'end_reason': result.end_reason, 'model_calls': len(llm.records)})
        print(json.dumps(summary[-1]), flush=True)
    (args.out_dir / 'summary.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')


if __name__ == '__main__':
    main()
