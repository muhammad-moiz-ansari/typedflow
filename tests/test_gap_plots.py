"""Optional standalone scientific figure verification."""
import pytest
pytest.importorskip('matplotlib',reason='Optional analysis extra is not installed')
from tests.test_gap_reports import fixture
from typedflow.eval.gaps import build_gap_reports


def test_figures_are_standalone_and_evidence_labelled(tmp_path):
    build_gap_reports(fixture(),tmp_path/'plots',evidence='synthetic')
    paths=list((tmp_path/'plots').glob('*.svg'))
    assert len(paths)==5
    assert all('SYNTHETIC' in p.read_text() and '<svg' in p.read_text() for p in paths)
