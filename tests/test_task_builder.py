"""Shared task building preserves contents and refuses silent domain omissions."""
import json
from pathlib import Path
import pytest
from typedflow.tasks.build_tasks import build_domains,write_domains


def test_existing_domain_records_and_determinism(tmp_path):
    built=build_domains(['crm','product'])
    assert built==build_domains(['crm','product'])
    for domain,rows in built.items():
        stored=[json.loads(line) for split in ['dev','test'] for line in Path(f'data/tasks/{domain}/{split}.jsonl').read_text().splitlines()]
        assert sorted(rows,key=lambda r:r['task_id'])==sorted(stored,key=lambda r:r['task_id'])
    write_domains(['crm','product'],tmp_path)
    first={str(p.relative_to(tmp_path)):p.read_bytes() for p in tmp_path.rglob('*.jsonl')}
    write_domains(['crm','product'],tmp_path)
    assert first=={str(p.relative_to(tmp_path)):p.read_bytes() for p in tmp_path.rglob('*.jsonl')}


@pytest.mark.parametrize('domains',[[],['product','product'],['unknown'],['crm','scheduling']])
def test_invalid_or_missing_domain_writes_nothing(domains,tmp_path):
    with pytest.raises(ValueError):write_domains(domains,tmp_path)
    assert list(tmp_path.iterdir())==[]
