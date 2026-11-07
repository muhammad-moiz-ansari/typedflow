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


def source_provider(base, frames):
    """Replay only recorded requests, even when unrelated cache entries exist."""
    from tools.replay_dev_records import RecordedLLM
    from typedflow.experiments.conditions import fingerprint
    from typedflow.llm.cache import OfflineCacheMiss
    class StrictRecordedLLM(RecordedLLM):
        def complete(self, messages, purpose, rep=0):
            key = (purpose, rep, fingerprint(messages))
            if not self.frames.get(key):
                self.unmatched.append(key)
                raise OfflineCacheMiss('Request absent from source recording')
            return super().complete(messages, purpose, rep)
    provider = StrictRecordedLLM(base)
    provider.bind(frames)
    return provider


def verify_source(row, name, task, spec, profile, config, limits):
    """Reject mismatched evidence before running tools or creating outputs."""
    if (row['case'] != name or row['task_id'] != task['task_id']
            or task['split'] != 'dev'
            or row['evidence_kind'] != 'controlled_live_dev_acceptance'
            or row['model_profile'] != profile.model_dump()
            or row['fault_config'] != config.to_dict()
            or row['budget'] != asdict(limits)
            or row['runtime']['belief'].get('input') != task['inputs']
            or row['runtime']['spec_versions'][0]['spec'] != spec):
        raise ValueError('Source case/task/profile/schedule/budget/initial plan differs')
    from typedflow.experiments.conditions import fingerprint
    if row.get('task_sha256') and row['task_sha256'] != fingerprint(task):
        raise ValueError('Source task hash differs')


def verify_replay(result, usage, row):
    """Preserve failures and logical costs; timing/cache status may differ."""
    value, old = asdict(result), row['runtime']
    for key in ('terminal', 'final_output', 'state', 'end_reason', 'belief', 'final_store',
                'spec_versions', 'recovery_decisions', 'faults_realised', 'faults_rejected',
                'recoverable', 'experiment_valid', 'tool_calls'):
        if value[key] != old[key]:
            raise ValueError(f'Offline recovery differs: {key}')
    for key in ('in_tokens', 'out_tokens', 'usage_complete'):
        if usage[key] != row['usage'][key]:
            raise ValueError(f'Offline logical usage differs: {key}')
    if usage['inference_in_tokens'] or usage['inference_out_tokens']:
        raise ValueError('Offline replay reports fresh inference')


def main(argv=None):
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
    parser.add_argument('--allow-live', action='store_true', help='Explicitly permit the bounded five-case local-model check')
    parser.add_argument('--source', type=Path, help='Original case records for exact offline failure/usage replay')
    parser.add_argument('--models', type=Path, default=ROOT / 'configs/models.yaml')
    parser.add_argument('--model', default='qwen35', help='Explicit dev profile; does not change canonical model roles')
    args = parser.parse_args(argv)
    if not args.offline and not args.allow_live:
        parser.error('Live access requires --allow-live; use --offline --source for recorded evidence')
    if args.offline and args.allow_live:
        parser.error('--offline and --allow-live are mutually exclusive')
    if args.out_dir.exists():
        parser.error('Output directory must be fresh')
    if args.source and not args.offline:
        parser.error('--source is only for offline replay')
    if args.offline and not args.cache.is_file():
        parser.error('Offline mode requires an existing cache')
    profile = load_profile(args.models, args.model)
    from typedflow.experiments.conditions import fingerprint
    cache = open_cache(args.cache, {'evidence_kind': 'controlled_live_dev_acceptance',
                                   'profile_sha256': fingerprint(profile.model_dump()), 'fixture_sha256': None})
    task = json.loads((ROOT / 'data/tasks/crm/dev.jsonl').read_text().splitlines()[0])
    spec = json.loads((ROOT / f"typedflow/baselines/manual/crm_{task['template']}.json").read_text())
    catalog = load_domains(('common', 'crm'))
    assert validate(spec, task, catalog=catalog).valid
    provenance = collect_provenance()
    cases = [('retry', 'timeout', True, 2), ('fallback', 'unavailable', True, 2),
             ('drift-approved', 'schema_drift', True, 2),
             ('drift-rejected', 'schema_drift', False, 2),
             ('budget-zero', 'schema_drift', True, 0)]
    sources = {}
    if task['split'] != 'dev':
        raise ValueError('Controlled acceptance is dev-only')
    if args.source:
        for name, kind, _, cap in cases:
            row = json.loads((args.source / f'{name}.json').read_text(encoding='utf-8'))
            verify_source(row, name, task, spec, profile, schedule(task['task_id'], kind), BudgetLimits(cap, 20, 4000))
            sources[name] = row
    args.out_dir.mkdir(parents=True)
    summary = []
    for name, kind, approve, cap in cases:
        approvals = []
        def callback(proposal):
            approvals.append({'proposal': proposal, 'approved': approve, 'source': 'scripted_user_choice'})
            return approve
        original_record = None
        base = OllamaAdapter(profile, cache=cache, offline=args.offline)
        if not args.offline:
            from gpu_guard import wait_cool, require_memory
            original_verify = base._verify_identity
            def paced_verify(original=original_verify):
                wait_cool(70, 'before controlled live inference', poll_seconds=5)
                require_memory(2)
                return original()
            base._verify_identity = paced_verify
        recorded = None
        if args.source:
            original_record = sources[name]
            recorded = source_provider(base, original_record['llm_calls'])
        llm = CapturedLLM(recorded or base, profile.model_dump())
        config = schedule(task['task_id'], kind)
        controller = RepairController(llm, approval_callback=callback)
        result = run_workflow(spec, task['inputs'], catalog=catalog, task=task,
                              fault_config=config, recovery_controller=controller,
                              budget_limits=BudgetLimits(cap, 20, 4000))
        oracle = evaluate(task, result.terminal, result.final_output, result.final_store)
        if recorded and recorded.unmatched:
            raise ValueError(f'Unrecorded offline request: {recorded.unmatched}')
        if recorded and any(recorded.frames.values()):
            raise ValueError('Source contains unconsumed model requests')
        if original_record:
            verify_replay(result, logical_totals(llm.records), original_record)
        installed = {d['decision'] for d in result.recovery_decisions if d.get('installed')}
        if name in ('retry', 'fallback'):
            accepted = oracle.passed and name in installed
        elif name == 'drift-approved':
            accepted = (oracle.passed and bool(approvals) and approvals[-1]['approved'] is True
                        and 'patch' in installed and len(result.spec_versions) > 1)
        elif name == 'drift-rejected':
            accepted = (bool(approvals) and approvals[-1]['approved'] is False
                        and result.end_reason == 'approval_rejected' and result.terminal == 'abstained'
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
                  'split': 'dev', 'replay_verified': bool(original_record),
                  'task_sha256': fingerprint(task),
                  'script_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
        if args.source:
            record['source_sha256'] = hashlib.sha256((args.source / f'{name}.json').read_bytes()).hexdigest()
        (args.out_dir / f'{name}.json').write_text(json.dumps(record, indent=2, allow_nan=False), encoding='utf-8')
        summary.append({'case': name, 'oracle_pass': oracle.passed, 'terminal': result.terminal,
                        'acceptance_pass': accepted,
                        'end_reason': result.end_reason, 'model_calls': len(llm.records)})
        print(json.dumps(summary[-1]), flush=True)
    (args.out_dir / 'summary.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')


if __name__ == '__main__':
    main()
