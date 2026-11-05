"""Build deterministic product tasks, without modifying Phase 1 datasets."""
import json
from pathlib import Path
from typedflow.catalog import load_domains
from typedflow.tasks.templates._base import build_task,pick_instances
from typedflow.tasks.templates import (product_budget_shortlist,product_ram_shortlist,
    product_currency_quote,product_reviewed_choice,product_multicity_choice)

TEMPLATES=[product_budget_shortlist,product_ram_shortlist,product_currency_quote,
           product_reviewed_choice,product_multicity_choice]
INFEASIBLE={('currency_quote',5),('reviewed_choice',5)}


def build_all() -> list[dict]:
    """Build five dev and twenty test tasks, including two infeasible tests."""
    catalog=load_domains()
    return [build_task(mod,p,i,catalog,(mod.NAME,i) in INFEASIBLE)
            for mod in TEMPLATES for i,p in enumerate(pick_instances(mod,catalog),1)]


def main(out_dir: str='data/tasks/product') -> None:
    """Write the selected dev/test records in deterministic order."""
    out=Path(out_dir);out.mkdir(parents=True,exist_ok=True)
    tasks=build_all()
    for split in ['dev','test']:
        rows=[t for t in tasks if t['split']==split]
        (out/f'{split}.jsonl').write_text(''.join(json.dumps(t,sort_keys=True)+'\n' for t in rows),encoding='utf-8')
        print(split,len(rows))


if __name__=='__main__':main()
