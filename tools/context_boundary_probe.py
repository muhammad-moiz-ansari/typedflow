"""One isolated oversized-input probe; not a benchmark task. Run under the GPU guard."""
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import random
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main():
    import argparse
    from typedflow.llm.ollama import OllamaAdapter, ContextOverflow
    from typedflow.llm.profiles import load_profile
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error('Choose a fresh output file')
    rng = random.Random(4015)
    data = ' '.join(f'{rng.getrandbits(64):016x}' for _ in range(20000))
    messages = [{'role': 'system', 'content': 'This is a context-boundary test. Return only the empty JSON object {}.'},
                {'role': 'user', 'content': data + '\nReturn only {}.'}]
    profile = load_profile(ROOT / 'configs/models.yaml', 'qwen3')
    llm = OllamaAdapter(profile)
    record = {'evidence_kind': 'controlled_context_boundary_probe', 'profile': profile.model_dump(),
              'recipe': 'random.Random(4015), 20000 sequential getrandbits(64), 16-digit hex separated by spaces',
              'messages_sha256': hashlib.sha256(json.dumps(messages, sort_keys=True).encode()).hexdigest(),
              'input_chars': sum(len(m['content']) for m in messages), 'overflow_rejected': False,
              'script_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    try:
        response = llm.complete(messages, 'generate', 0)
        record.update(accepted=True, response=response.text,
                      finding='Oversized probe accepted; do not claim input truncation is disabled.')
    except Exception as exc:
        record.update(accepted=False, error_type=type(exc).__name__, error=str(exc),
                      overflow_rejected=isinstance(exc, ContextOverflow))
    record['calls'] = [asdict(call) for call in llm.calls]
    args.output.write_text(json.dumps(record, indent=2), encoding='utf-8')
    print(json.dumps({k: record[k] for k in ('accepted', 'overflow_rejected')}))


if __name__ == '__main__':
    main()
