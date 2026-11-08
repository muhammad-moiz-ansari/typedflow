# Phase 2 paper working source

`main.tex` uses the actual IEEEtran conference class. `references.bib` contains
26 cited entries: 21 research papers with arXiv-issued DOI links and five official
technical documentation/source references with official URLs. The supplied brief
permits official URLs for references without a DOI. `reference-metadata.json`
preserves the metadata fetched from official arXiv abstract pages; paper entries
are cited as preprints, not assigned invented conference bibliographic details.

The reviewed submission paper is ten pages including references and incorporates the full-60, three-repeat-subset and exploratory X1 evidence. Its exact hash and checks are in quality-check.json. The source retains limitations and does not claim all research gaps are fully resolved. Actual Turnitin reports and group-head submission remain required.

## Rebuild

From this directory, with a standard LaTeX installation:

```text
latexmk -pdf main.tex
```

Or use the standalone Tectonic compiler:

```text
tectonic main.tex --keep-logs
```

Compiler package caches and binaries are not included in the source ZIP.
Regenerate the source evidence with `python tools/build_submission_evidence.py`
from the repository root. The tables are traceable to the CSVs and source hashes
under `submission/evidence/`; the original records remain in `results/`.

## Before submission

- Review every numerical claim against the evidence; do not turn development
  results into held-out findings by changing the wording.
- Update the draft if approved additional experiments finish. Use actual outcomes,
  including provider-invalid observations, rather than inserting expected results.
- The paper now includes two distinct full-TF held-out success examples and a separately labelled conditional X1 patch case.
- Confirm 8Ã¢â‚¬â€œ10 pages including references, resolved citations and clean rendering.
- Obtain real similarity and AI-writing reports on the exact final PDF. Changes
  after the reports require new reports. No report is generated or fabricated here.
- Create the reviewed `phase2-final` release and complete the submission checklist
  in `docs/PHASE2_SUBMISSION_STATUS.md`.

The final PDF uses the required submission name. The source includes no TODO markers, invented result cells or
unverified member-email placeholders.
