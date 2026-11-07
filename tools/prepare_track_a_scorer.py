"""Download a pinned official matching-model snapshot into an explicit D: cache.

Run with the isolated scorer interpreter. This does not load torch or use a GPU.
"""
import argparse
import hashlib
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cache-dir', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--revision', help='Exact Hugging Face revision; first setup records resolved HEAD')
    args = parser.parse_args()
    from huggingface_hub import model_info, snapshot_download
    name = 'sentence-transformers/all-mpnet-base-v2'
    revision = args.revision or model_info(name).sha
    snapshot = Path(snapshot_download(name, revision=revision, cache_dir=str(args.cache_dir),
        allow_patterns=['config.json', 'modules.json', 'sentence_bert_config.json',
                        'tokenizer_config.json', 'special_tokens_map.json', 'tokenizer.json',
                        'vocab.txt', '1_Pooling/config.json', 'model.safetensors']))
    if not (snapshot / 'model.safetensors').is_file():
        raise ValueError('Pinned matching-model weights are missing')
    files = {p.relative_to(snapshot).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
             for p in snapshot.rglob('*') if p.is_file()}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps({'model': name, 'revision': revision,
        'snapshot': str(snapshot), 'device': 'cpu', 'files_sha256': files}, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'model': name, 'revision': revision, 'snapshot': str(snapshot)}))


if __name__ == '__main__':
    main()
