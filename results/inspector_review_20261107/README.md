# Offline inspector review — 7 November 2026

Browser: ChatGPT in-app browser (inventory ID 2). Engine/version was not
independently identified. No other desktop browser was available.

- `desktop.jpg`: 1280×900, original and repaired scripted-demo versions side by
  side, Graphviz previews and Mermaid source. Successful output is visible above.
- `narrow.jpg`: 390×844 viewport, the same demo with stacked version presentation.
- `manifest.json`: scope, exact viewports, evidence paths, screenshot hashes and
  test counts. These screenshots are UI evidence, not model-quality measurements.

The browser also showed the saved scripted rejection with null output and one
installed version; the current real-model failed-patch replay with acceptance
“not passed”; and a clear missing-file error. Uploads/multi-run/long-diff/malformed
data were covered by actual Streamlit AppTest checks. No loaded record executed
a workflow/model. No new model inference occurred.

Cross-browser and physical-device checks remain pending. The temporary server
was stopped and the viewport override reset. See
[the full setup review](../../docs/INSPECTOR_SETUP_REVIEW_20261107.md).
