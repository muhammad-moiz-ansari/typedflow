"""Track A hardware pacing and server preflight; run inside gpu_guard.py."""
import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from gpu_guard import require_memory, wait_cool
from typedflow.eval import track_a
from typedflow.llm.ollama import OllamaAdapter
from typedflow.llm.profiles import load_profile


def main():
    probe = argparse.ArgumentParser(add_help=False)
    probe.add_argument('--models', type=Path, default=ROOT / 'configs/models.yaml')
    probe.add_argument('--model', default='qwen35')
    args, _ = probe.parse_known_args()
    if '--allow-live' in sys.argv:
        # Fail before writing any observations if the server is unavailable.
        OllamaAdapter(load_profile(args.models, args.model))._verify_identity()
    original = OllamaAdapter._verify_identity
    def paced(self):
        wait_cool(70, 'before Track A fresh inference', poll_seconds=5)
        require_memory(2)
        return original(self)
    OllamaAdapter._verify_identity = paced
    return track_a.main()


if __name__ == '__main__':
    raise SystemExit(main())
