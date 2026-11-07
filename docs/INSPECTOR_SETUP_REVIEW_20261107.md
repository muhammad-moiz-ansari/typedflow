# Remaining-work Phase 3: inspector and supported setup

Reviewed 7 November 2026 on clean `dev-moiz` at `35b9d06`. Scope is the Nov 7
handoff's Phase 3 only. No model inference/downloads, policy changes, branch
operations, hosted CI dispatch or Phase 4 analysis work were performed.

## Demonstrated issue and minimal correction

The inspector opened the older approved/rejected demo, but rejected the current
acceptance JSON with “Object contains no recognized run fields.” Current records
wrap execution data under `runtime`, while the loader only understood flat rows
and the older `result` wrapper. Normalization now supports `runtime` without
modifying files, retaining evidence/profile/source metadata and the recorded
oracle result. This also makes current diagnosis records inspectable by the CLI.
Malformed runtime wrappers still fail explicitly.

The viewer identifies case names when there is no run ID, labels offline replay
as replay rather than a new observation, and displays the recorded acceptance
status. An invalid model patch remains “not passed,” with abstained/null output.
No validation or recovery outcome is changed by loading the file.

No responsive layout defect was demonstrated: existing Streamlit columns stack
at narrow width. No speculative CSS/layout rewrite or new Mermaid renderer was
added. Graphviz preview plus Mermaid source remains the current presentation.

## Browser evidence (U2 partial)

Browser available through inventory: **ChatGPT in-app browser, ID 2**. The other
available surface was MCP Apps, not a second desktop browser. No Chrome/Edge/
Firefox surface was available, so cross-browser coverage is still pending.
Browser engine/version was not independently identified; do not infer it from
the app name. The following are viewport tests, not physical-device tests:

| Viewport | Record / checks | Outcome |
| --- | --- | --- |
| 1280 × 900 | `results/phase7_demo/approved.json`: successful scripted recovery, two versions, side-by-side diagrams/source, validation and long structural diff | Readable; scrolling inspected; screenshot `desktop.jpg` |
| 390 × 844 | Same record: stacked versions, diagram/source and validation; no overlap observed | Readable; screenshot `narrow.jpg` |
| 390 × 844 | `results/recovery_acceptance_preparation_20261107/drift-approved.json` | Correctly shows case name, offline-replay label, acceptance not passed and abstention after loader fix |
| 390 × 844 | `results/phase7_demo/rejected.json` | Shows `approval_rejected`, null output and original version only |
| Narrow browser | Missing recording path | Visible “Cannot load recording” error, not a crash |

Screenshots are in [the evidence directory](../results/inspector_review_20261107/).
Viewport overrides were reset and the temporary loopback server stopped.
Actual Streamlit AppTest checks additionally cover multi-run selection, upload
priority/BOM/malformed and binary files, long JSON/diffs (including inert script
text), and current runtime wrappers with network/model calls forbidden. Browser
file-upload interaction and another browser/physical-device review remain open.

## Import and setup checks (S1/R1 partial)

The pinned Sherpa source is `679f4fabd706cff1e4e2455807d0540b55d6f6b8`.
Fresh-process imports of real Sherpa/runtime/interactive/evaluator components
passed with `nltk.download` and connection attempts set to raise. This is a
failure sentinel, not suppression that returns successful downloads. Redundant
production suppression was removed from interactive execution, evaluator imports
and the dev pilot. Historical test-local wrappers are left alone; no unrelated
test cleanup was attempted. Pilot metadata now truthfully reports no suppression.

A scratch source copy was built/installed as `typedflow-0.2.0` into
`tmp/nov7-phase3-installed`, without installing project dependencies or models.
The first no-isolation attempt exposed missing local wheel tooling; an isolated
build completed using build tooling only. The pure-Python wheel was built by the
system packaging frontend, then checked using supported **Python 3.13.12** with
the existing pinned dependency environment and actual sibling Sherpa. This is a
local package-install smoke check, **not** a clean-machine dependency resolution
or evidence that Sherpa runs on the system Python 3.14.

Existing `.github/workflows/tests.yml` was reviewed, not recreated. It already
uses Python 3.12, pinned Sherpa and a separate optional-inspector job. Added
`set -o pipefail` to its pytest/tee pipeline so a failing pytest exit cannot be
masked by a successful log-writing command. Hosted GitHub Actions execution and
clean-clone final reproduction are not established by these local checks.

Recorded tests:

- 76 focused import/inspection/real-Sherpa runtime/supervision tests passed.
- All 6 optional Streamlit AppTest checks passed with scratch UI dependencies.
- Full core regression: 630 passed, 1 optional Streamlit module skipped in the
  ordinary environment; its checks were run separately as above.
- Installed-package runtime smoke executes the manual order-count plan to
  `{"count":4}` without a provider and loads the current failed recovery record.

```powershell
$env:PYTEST_DISABLE_PLUGIN_AUTOLOAD = '1'
$env:PYTHONDONTWRITEBYTECODE = '1'
tmp/python313/python.exe -m pytest -q tests/test_supported_imports.py tests/test_inspection.py tests/test_sherpa_runtime.py tests/test_supervised_runtime.py --basetemp tmp/nov7-phase3-focused
tmp/python313/python.exe -m pytest -q --basetemp tmp/nov7-phase3-regression
# In a supported environment with [inspector] installed:
python -m pytest -q tests/test_inspector_streamlit.py
```

Windows asyncio-based tests ran outside the sandbox. The optional UI dependency
directory is separate from the runtime environment; no timezone/model profile was
changed. `tmp/` already covers build/install/test scratch in `.gitignore`; evidence
screenshots deliberately remain visible for review.

## Practical offline review and open decisions

Start the optional viewer in a supported environment:

```powershell
python -m pip install -e ".[dev,inspector,sherpa]"
python -m streamlit run app/inspector.py
```

The installation command is for a prepared/authorized setup, not a claim that this
phase fetched the Sherpa dependency anew. No Ollama model is needed for inspection.
Choose these saved recordings in turn:

1. `results/phase7_demo/approved.json` — scripted model and approval; valid
   patch installed, two versions and count 4. Not live model-quality evidence.
2. `results/phase7_demo/rejected.json` — scripted rejection, version 0 retained,
   abstained/null output. Compare the candidate in decisions with the active spec.
3. `results/recovery_acceptance_preparation_20261107/drift-approved.json` —
   offline replay of a real model failure. Proposed patch rejected, token budget
   prevents another request, no approval reached. Do not confuse its case name
   with a successful approved patch.

CLI-only inspection also works without the optional viewer or a model:

```powershell
python -m typedflow.cli inspect results/phase7_demo/approved.json --show
python -m typedflow.cli inspect results/phase7_demo/rejected.json --show
python -m typedflow.cli inspect results/recovery_acceptance_preparation_20261107/drift-approved.json --show
```

**U3 is still a decision for the reviewer:** accept local Graphviz preview plus
copyable Mermaid source, or explicitly request a local Mermaid renderer to meet
literal rendered-Mermaid wording. This phase does not select that alternative.
**U2** still needs another browser/physical-device coverage; **R1** still needs
hosted CI and a clean-environment installation. **L6/L8** and freeze/full-grid
gates are unchanged and require an available authorized model host/team decisions.
