"""One task-builder entry point; fail explicitly when a requested domain is missing."""
from __future__ import annotations
import argparse
from collections import Counter
import importlib
import importlib.util
import json
from pathlib import Path
from typing import Sequence

DOMAINS=('product','crm','scheduling')


def build_domains(domains: Sequence[str]) -> dict[str,list[dict]]:
    """Build and validate selected domains before writing any output files."""
    if not domains or len(set(domains))!=len(domains):
        raise ValueError('Choose one or more distinct domains')
    built={}
    for domain in domains:
        if domain not in DOMAINS:raise ValueError(f'Unknown task domain: {domain}')
        module_name=f'typedflow.tasks.{domain}_builder'
        if importlib.util.find_spec(module_name) is None:
            raise ValueError(f'{domain} builder is not implemented; select available domains explicitly with --domains')
        rows=importlib.import_module(module_name).build_all()
        if len(rows)!=25 or Counter(r['split'] for r in rows)!={'dev':5,'test':20}:
            raise ValueError(f'{domain}: expected 5 dev and 20 test tasks')
        if len({r['task_id'] for r in rows})!=25 or any(r['domain']!=domain for r in rows):
            raise ValueError(f'{domain}: duplicate IDs or incorrect domain')
        if sum(not r['feasible'] for r in rows)!=2 or any(not r['feasible'] for r in rows if r['split']=='dev'):
            raise ValueError(f'{domain}: expected exactly two infeasible test tasks')
        built[domain]=rows
    return built


def write_domains(domains: Sequence[str], out_dir: Path) -> None:
    """Write deterministic JSONL; no partial output on a missing requested domain."""
    built=build_domains(domains)
    for domain,rows in built.items():
        folder=out_dir/domain;folder.mkdir(parents=True,exist_ok=True)
        for split in ['dev','test']:
            text=''.join(json.dumps(r,sort_keys=True)+'\n' for r in rows if r['split']==split)
            (folder/f'{split}.jsonl').write_text(text,encoding='utf-8',newline='\n')


def main(argv: list[str]|None=None) -> int:
    """CLI: explicitly select implemented domains until scheduling is available."""
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--domains',nargs='+',choices=DOMAINS,default=list(DOMAINS))
    parser.add_argument('--out-dir',type=Path,default=Path('data/tasks'))
    args=parser.parse_args(argv)
    try:write_domains(args.domains,args.out_dir)
    except ValueError as exc:parser.error(str(exc))
    print('Built: '+', '.join(args.domains))
    return 0


if __name__=='__main__':raise SystemExit(main())
