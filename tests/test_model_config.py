"""The default experiment configuration cannot silently select a paid provider."""
import json
from pathlib import Path


def test_two_pinned_local_models_and_zero_paid_default():
    config = json.loads(Path('configs/models.yaml').read_text(encoding='utf-8'))
    assert config['allow_paid_api'] is False
    assert config['concurrency'] == 1
    assert config['primary'] != config['secondary']
    assert len(config['models']) == 2
    for name in (config['primary'], config['secondary']):
        model = config['models'][name]
        assert model['provider'] == 'ollama'
        assert model['base_url'] == 'http://127.0.0.1:11434'
        assert len(model['digest']) == 64
        assert model['temperature'] == 0 and model['thinking'] is False
        assert model['max_output_tokens'] == 1500
        assert model['input_usd_per_million'] == model['output_usd_per_million'] == 0
