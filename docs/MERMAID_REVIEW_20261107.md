# Rendered Mermaid and browser upload follow-up

7 November 2026; started clean on `dev-moiz` at `b1f5ed5`.

The user authorized rendered Mermaid if useful. The inspector now uses native
`st.mermaid_chart` for each workflow version, matching CONTEXT's diagram format.
Graphviz remains an expandable alternative; Mermaid source remains copyable.
The inspector extra requires Streamlit >=1.67,<2, the locally verified version
with its bundled Mermaid renderer. No CDN, additional rendering service, custom
JavaScript component or model is needed. The CLI is unchanged.

Real in-app browser observations:

- Approved scripted demo: two rendered Mermaid state diagrams, count 4 and
  original/patch versions. These remain scripted results, not live-model evidence.
- 1280×900 desktop: versions appear side by side, with readable diagram labels
  and expandable Graphviz alternatives.
- 390×844 narrow viewport: columns stack and Mermaid fits the available width.
  This is a viewport check, not a physical-device test.
- Uploading scratch `bad.json` through the actual file chooser produces
  `Cannot load recording: Invalid recording at line 1: Expecting property name
  enclosed in double quotes...`; the inspector shows an error rather than a crash.
  Earlier single JSON and multi-run JSONL upload/selection checks remain preserved.
- Viewport override was reset after checking. Screenshots are in
  `results/mermaid_review_20261107/` (`desktop.jpg`, `narrow.jpg`,
  `malformed-upload.jpg`).

U3 and the real-browser upload follow-up are closed. U2's second-browser and
physical-device coverage remain unverified: browser inventory exposes only the
in-app browser plus MCP Apps, not a second browser or physical device.

The actual repository Actions page was opened read-only and returned GitHub's
404 page with a Sign in link. Thus R1 still needs authenticated hosted job evidence
for the source under review. The supplied earlier run #29 failed before the
installed-Sherpa provenance fix; the new local commit is `b1f5ed5`. No hosted pass
can be inferred from local tests, a local commit or a signed-out 404.

Verification command (supported fresh environment from the preceding setup):

```powershell
$env:PYTEST_DISABLE_PLUGIN_AUTOLOAD='1'
$env:PYTHONDONTWRITEBYTECODE='1'
tmp/pending-clean-venv/Scripts/python.exe -m pytest -q tests/test_inspection.py tests/test_inspector_streamlit.py tests/test_experiment_pilot.py tests/test_supported_imports.py
```

The AppTest assertion checks the actual fenced Markdown element used on the wire
by native `mermaid_chart`; the browser additionally verifies rendered images.
Final focused regression: **24 passed in 43.07 seconds**, no skips or warnings.
The temporary loopback server was stopped after verification.
Existing upload malformed/binary/empty cases and inert-content checks still run.
No policies, model configuration, task splits or existing results/caches changed.
No `.gitignore` change was needed: scratch remains under ignored `tmp/` and review
screenshots intentionally remain visible. Changes are unstaged; no Git writes or
workflow dispatch were performed.
