# The PDF in this folder is stale

`Phase2_G2-03_23I-0612_Paper_DRAFT.pdf` was built on 7 November from the repetition-0-only text. `submission/paper/main.tex` was updated on 8 November with held-out repetitions 1 and 2 and the held-out LangGraph baseline (three repetitions), and the source ZIP in `../source/` matches the new text. No LaTeX compiler was available on the machine that made the update, so the PDF was not rebuilt.

Rebuild (from `submission/paper`): `tectonic main.tex --keep-logs` or `latexmk -pdf main.tex`, or upload the source ZIP to Overleaf (IEEEtran class). Then check that the result is 8-10 pages including references, that the table "Held-out correct / 15 tasks, repetitions 0 / 1 / 2" renders, and re-inspect every page. The new text adds one small table and about 30 lines. Regenerate the Turnitin and AI-writing reports for the exact final PDF. Delete this note when the PDF is rebuilt.
