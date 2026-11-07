# Deadline amendment: 450 observations first

The group head requested a substantial runtime reduction, then explicitly approved: "okay lets do 450 first then if i get time we can do that". The amendment retains all 15 task IDs/templates and all five grids, but takes only repetition 0 (seed 4015). This is a single-run evaluation and does not fulfill the original three-repeat requirement. No test-outcome-based task selection, prompt changes or acceptance changes are permitted.

| Grid | Rows |
| --- | ---: |
| g1 | 105 |
| g2 | 150 |
| abl | 30 |
| g3 | 75 |
| base | 90 |
| Total | 450 |

The original guarded run was stopped with 145 saved rows: 105 in repetition 0 and 40 in repetition 1. All 145 remain unchanged under results/heldout_reduced_20261107. Only the complete 105-row first repetition is copied to the separate results/heldout450_20261107 package; dictionary equality and the record audit confirmed no changes and zero contract errors. Nine invalid observations remain present. The 40 partial next-repetition rows are not pooled into the single-run result.

The continuation uses the original v1-freeze checkout at 839b8ca, unchanged task/model/runtime/validator/repair settings, and the explicit repetition amendment. The original tag is not moved. Its exact inputs, approval, source reuse hash and new driver hash are recorded under the fresh output directory. SQLite backup copies the existing cache consistently; repetition-specific cache keys prevent other seeds from becoming repetition-0 measurements. New R-L calls use a separate fresh cache.

The helpers are versioned here for reproduction, but execution remains in the original frozen checkout to preserve provenance. From that checkout, copy tools/run_heldout450.py and tools/run_heldout450.ps1 from this follow-up revision into tmp/ with the same filenames. Run the Python helper with --prepare --stage g1 once to verify/copy the completed first-repetition source rows, then the PowerShell helper to execute g2/abl/g3/base. The preserved original results/cache and exact recorded physical task bytes are required. Existing output identity mismatches must fail, never be bypassed.

The launcher uses 70 C launch/pre-request, 86 C stop and 2 GiB RAM floor, preserving completed rows on guard interruptions. Native process logs are redirected separately so harmless dependency warnings cannot terminate PowerShell through its stderr handling. At the first check, g1 105 and g2 71 rows were saved. Audits, exact offline replay, final analysis and paper updates remain pending. Final evidence/caches will be packaged after the active run completes, not copied inconsistently while writing.

Three repetitions can be resumed later from the preserved original run. Until then, no repetition-based standard deviation or three-run compliance may be claimed.
