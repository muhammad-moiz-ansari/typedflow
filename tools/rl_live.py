"""Run the independent R-L runner under the existing GPU/RAM guard."""
import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from gpu_guard import wait_cool, require_memory
from typedflow.eval import rl_run
from typedflow.llm.ollama import OllamaAdapter
from typedflow.llm.profiles import load_profile


if __name__ == '__main__':
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument('--models', type=Path, default=ROOT / 'configs/models.yaml')
    parser.add_argument('--model', default='qwen35')
    args, _ = parser.parse_known_args()
    if '--allow-live' in sys.argv:
        OllamaAdapter(load_profile(args.models, args.model))._verify_identity()
    verify = OllamaAdapter._verify_identity
    def paced(self):
        wait_cool(70, 'before R-L fresh inference', poll_seconds=5)
        require_memory(2)
        return verify(self)
    OllamaAdapter._verify_identity = paced
    raise SystemExit(rl_run.main())
