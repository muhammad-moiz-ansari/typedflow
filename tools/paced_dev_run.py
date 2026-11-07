"""Hardware-only pacing for the canonical dev runner; run under gpu_guard.py.

Wait before identity verification on cache misses, outside the adapter's API
latency timer. Cached completions never invoke the hook. Payloads, cache keys,
decoding, condition identities and plan selection are unchanged.
"""
import hashlib
import json
from pathlib import Path
import runpy
import sys
from time import perf_counter

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from gpu_guard import wait_cool, require_memory
from typedflow.llm.ollama import OllamaAdapter


def main():
    original = OllamaAdapter._verify_identity
    def paced(self):
        began = perf_counter()
        wait_cool(70, 'before fresh inference', poll_seconds=5)
        require_memory(2)
        print(json.dumps({'pacing_wait_ms': (perf_counter() - began) * 1000,
                          'fresh_start_max_c': 70}), flush=True)
        return original(self)
    OllamaAdapter._verify_identity = paced
    print(json.dumps({'hardware_pacing': True, 'fresh_start_max_c': 70,
                      'cooling_poll_seconds': 5,
                      'guard_sha256': hashlib.sha256(Path(__file__).with_name('gpu_guard.py').read_bytes()).hexdigest(),
                      'script_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}), flush=True)
    try:
        runpy.run_module('typedflow.eval.run', run_name='__main__')
    finally:
        OllamaAdapter._verify_identity = original


if __name__ == '__main__':
    main()
