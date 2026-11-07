# Browser and clean-environment follow-up — 7 November 2026

Scope: the first two steps in the pending-work sequence (browser/upload review,
then clean dependencies/CI), not another experimental phase. Started with a clean
`dev-moiz` at `74ffb93148d634666c2821a0ccd8bdff6e6061cd`. No inference, model
downloads, policy changes or Git writes were performed. Existing results/caches
were preserved; new dependency evidence is in
`results/pending_ui_setup_20261107/dependencies.txt`.

## Browser checks: U2 partial, U3 decision open

The local Streamlit inspector was opened in the available ChatGPT in-app browser.
These interactions were observed in the real browser, independently of AppTest:

| Action | Observed result |
| --- | --- |
| Upload `results/phase7_demo/approved.json` using the file chooser | File shown as `approved.json`, 43.1 KB; count 4 and two workflow versions displayed |
| Remove it and upload JSONL containing the existing approved and rejected demo records | File shown as `two-runs.jsonl`, 57.5 KB; both runs offered for selection |
| Select run 2, `interactive-14080da47a8e4b04a89d6a9d00e8a4d0` | `scripted_stub_drift_demo`, `abstained`, null final output, `approval_rejected`, version 0 only |

The JSONL is an ignored scratch fixture assembled from unchanged saved demos.
These are scripted-demo display checks, not successful live-model evidence.
Inspection loads saved data; no workflow or provider was started by these actions.

Browser automation timed out while attempting a screenshot and the malformed
upload follow-up. Reconnection and inventory also timed out. No fresh screenshot
or malformed-browser-upload result is claimed. The temporary server was stopped.
The previously recorded desktop/narrow viewport screenshots remain separate
evidence in `results/inspector_review_20261107/`.

Only the in-app browser was available; MCP Apps is not another desktop browser.
Remaining: another supported browser, a physical device if required, and the
real-browser malformed-upload/error follow-up. Headless invalid-upload coverage
already exists in `tests/test_inspector_streamlit.py`.

`CONTEXT.md` describes Mermaid workflow diagrams. Current Graphviz previews show
the same workflow information, with copyable Mermaid source. Mermaid rendering is
presentation only; it is not required for execution/recovery. The user asked why
it was needed; that is not a decision accepting or replacing the current preview.
No renderer was added. U3 still requires acceptance of the current presentation
or a decision to implement/test rendered Mermaid.

## Clean dependencies and CI: R1 partial

A new Python **3.13.12** virtual environment was created with
`include-system-site-packages = false`. Before installation, neither Pydantic nor
Sherpa was importable. Installed all declared dev/runtime/UI/analysis extras,
including Sherpa from its exact Git pin
`679f4fabd706cff1e4e2455807d0540b55d6f6b8` and `tzdata==2026.1`.
The installer reported 130 installed packages. `uv pip check` reported that all
130 installed packages were compatible. The dependency inventory records this
resolution; it is evidence, not a new project lockfile or changed dependency policy.

Focused verification in that environment: **7 passed** (all 6 actual Streamlit
AppTest cases plus the fresh-process real-Sherpa import check). The import test
forbids downloader/connection calls; the upload tests forbid model/network calls.
No optional UI skip is being counted as coverage. The interrupted first full-suite
attempt is not counted as a passing run. The detailed rerun completed with
**656 passed, no skips, 2 warnings in 854.83 seconds**, exit 0. Both warnings are
invalid docstring escape sequences in pinned Sherpa's `output_parsers/link_parse.py`
(lines 109 and 137); no upstream source was edited. Real Sherpa, scripted provider,
offline replay, UI and standalone plot checks all executed in this environment.
Saved logs: `results/pending_ui_setup_20261107/focused-tests.txt` and
`results/pending_ui_setup_20261107/regression-tests.txt`.

```powershell
$env:UV_CACHE_DIR = (Join-Path (Get-Location) 'tmp/uv-clean-cache')
$env:UV_PYTHON_DOWNLOADS = 'never'
uv venv --no-python-downloads --python tmp/python313/python.exe tmp/pending-clean-venv
uv pip install --python tmp/pending-clean-venv/Scripts/python.exe -e '.[dev,sherpa,inspector,analysis]'
uv pip check --python tmp/pending-clean-venv/Scripts/python.exe
$env:PYTEST_DISABLE_PLUGIN_AUTOLOAD = '1'
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
$env:MPLCONFIGDIR = (Join-Path (Get-Location) 'tmp/pending-clean-temp/mpl')
$env:TEMP = (Join-Path (Get-Location) 'tmp/pending-clean-temp')
$env:TMP = $env:TEMP
New-Item -ItemType Directory -Force $env:TEMP | Out-Null
tmp/pending-clean-venv/Scripts/python.exe -u -m pytest -q tests/test_inspector_streamlit.py tests/test_supported_imports.py --basetemp tmp/pending-clean-focused
tmp/pending-clean-venv/Scripts/python.exe -u -m pytest -vv --basetemp tmp/pending-clean-pytest
```

This is a fresh dependency environment on this Windows host, not a clean clone,
Linux CI result or completed frozen reproduction. Scratch Python was already
present; no Python interpreter or model weights were downloaded. Installing
Python libraries does not establish local-model compatibility.

The existing GitHub Actions workflow was read. A read-only unauthenticated request
to the verified origin repository's Actions API returned HTTP 404. That response
does not establish that CI failed or that the repository is missing; access may
be required. No push or workflow dispatch was attempted. Hosted CI remains open:
review authenticated core and inspector job results for the reviewed commit,
including whether real-Sherpa checks ran rather than skipped.

No `.gitignore` update was needed: all environment, installer cache and upload
scratch lives under the existing ignored `tmp/`; new review evidence stays visible.
