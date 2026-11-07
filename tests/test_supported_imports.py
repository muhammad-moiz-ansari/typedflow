"""Pinned Sherpa entry points import in a fresh process without downloads."""
from pathlib import Path
import subprocess
import sys


def test_production_imports_do_not_download_resources():
    code = '''
import nltk,socket
def forbidden(*args, **kwargs):
    raise AssertionError("Import attempted a download or connection")
nltk.download=forbidden
socket.create_connection=forbidden
import sherpa_ai
from typedflow.runtime.agent import run_workflow
from typedflow.interactive import execute
from typedflow.experiments.moiz import MoizSystems
from typedflow.eval.run import collect_provenance
assert collect_provenance()['sherpa_sha']=='679f4fabd706cff1e4e2455807d0540b55d6f6b8'
assert nltk.download is forbidden
print('offline imports passed')
'''
    result = subprocess.run([sys.executable, '-c', code], cwd=Path(__file__).resolve().parents[1],
                            capture_output=True, text=True, timeout=60)
    assert result.returncode == 0, result.stdout + result.stderr
    assert 'offline imports passed' in result.stdout
