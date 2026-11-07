# Stop handoff — 7 November 2026

## Start here

The user asked to stop and authorized conflict-free integration into main. **No
experiments remain running.** Ollama has no loaded model. Do not automatically
restart the original large grids, the shortened launcher, or DeepSeek.

The current deliverable is a complete **shortened evaluation**, not a claim that
every Phase 2 checklist item is satisfied. The final paper draft is
`output/pdf/Phase2_G2-03_23I-0612_Paper_DRAFT.pdf`; editable source ZIP is alongside
it under `output/source/`. It is eight IEEE two-column pages, with 26 cited
references and confirmed member names/emails. The latest PDF was compiled and
all eight rendered pages inspected. The source contains no TODO placeholders.

## Work completed

- Implemented/checked TypedFlow generation, typed validation, actual Sherpa
  execution, monitoring, bounded recovery, record inspection and reproducibility
  infrastructure. The full recorded local suite before the final documentation
  work was 682 passed / one optional plotting skip. Later focused selection and
  guard checks passed; hosted core/inspector/R-L workflows passed on f27cbfb.
- Official WorfBench evaluation: all 200 fixed tasks, S0/S1, two local models,
  one repetition, 800 observations. The 8B scores are complete; 4B official scores
  remain blocked by four retained provider failures. Sources and official scorer
  are pinned; replay does not count as new inference.
- Real LangGraph baseline and manual M0/M1 development comparison: completed and
  replayed. Earlier mismatched capability pilot is labelled diagnostic.
- Frozen reduced executable test evaluation: **420 observations** over 15
  predeclared tasks, one per template, one Qwen3.5 4B repetition. It contains
  g1=105, g2=150, ablation=30, budget caps=75 and M0/M1 controls=60.
- All 420 observations replay exactly with zero fresh inference. The generated
  records have zero contract-audit errors. Forty experiment-invalid observations
  remain retained and block formal confirmatory reporting.
- README, source-hashed CSV evidence export, gap-resolution table, submission
  audit and paper draft now include the reduced held-out findings.

Sherpa remains the real execution engine, pinned to fork commit
`679f4fabd706cff1e4e2455807d0540b55d6f6b8`. This batch changed TypedFlow; it made no
new edits in the separate Sherpa repository.

## Findings that must not be overstated

| Comparison | Recorded result |
| --- | --- |
| WorfBench 8B S0/S1 structural validity | 110/200 versus 137/200 |
| WorfBench 8B S0/S1 graph F1 | .459567 versus .454224; no semantic improvement |
| Held-out G1-B-dag / G1-V2 | 6/15 versus 1/15 correct |
| Held-out full TF | 0/15 correct at either fault rate |
| Held-out budget caps | 0/15 at every cap; no demonstrated success-cost frontier |
| Held-out manual M0/M1, no faults | 15/15 for each |
| Held-out manual M0/M1, rate .25 | 3/15 versus 5/15 |

The ordinary g2 rows realize no scheduled faults because generation fails too
early. Ablation reaches some recovery decisions, but effective valid live patching
and supervised acceptance/rejection of a real valid model proposal remain
unproven. Do not tune on these test outcomes or replace failures with expected
answers. A working scripted supervised demo is not live-repair evidence.

## Scope changes and preserved work

The user approved 1,350 rows, then requested 450 first, then a much larger cut in
remaining work. The original run stopped at 145 g1 rows (105 complete rep0 plus
40 partial rep1). The 450 continuation completed all 360 generated rows. Its
remaining held-out LangGraph model work was stopped; the 60 manual controls were
finished on CPU, giving 420. No completed row was discarded for its outcome.

Original directories are preserved locally. Their raw rows/caches, exact physical
task files and execution sources are also preserved inside
`results/heldout420_20261107/raw-snapshots.zip` with its SHA-256 manifest. The tag
`v1-freeze` stays at original commit `839b8ca`; it was not moved to the final
reporting commits. Replay must preserve recorded task JSON field order and
physical bytes. The initial failed replay is retained and excluded from the
verified 420-row replay. See the package README for reconstruction details.

DeepSeek was briefly considered and an ignored local key was authenticated. The
user then cancelled it. **No paid inference calls were made.** An unfinished
adapter/test prototype exists only as untracked files in the separate local
`tmp/typedflow-ci-fix` checkout; it is not part of the submission or an active job.
Do not run or publish that abandoned work accidentally. Never commit local keys.

## Next person's work, in order

1. Read the updated paper and `docs/PHASE2_SUBMISSION_STATUS.md`. Verify the final
   narrative and every numerical claim against `submission/evidence/heldout.csv`
   and `results/heldout420_20261107/summary.json`. Keep dev, held-out, WorfBench,
   controlled demos and replay clearly distinct.
2. Complete the human review of failure categories/representative trajectories
   and efficiency presentation. The paper currently distinguishes one successful
   generated dev example from a manual success; it does not claim two independent
   successful full-TF test tasks. Confirm all supervisor Phase 1 feedback,
   including anything communicated outside this repo, is addressed.
3. Decide whether to submit this honest partial evaluation or authorize a new
   study. Current coverage omits 45 test tasks, additional repetitions, held-out
   R-L and secondary executable replication. WorfBench is single-repeat too.
   These are disclosed limitations, not full three-repeat compliance. Do not
   launch more experiments merely because an old checklist says pending.
4. Review the final PDF and member details. If changing prose/tables, rebuild
   from `submission/paper/main.tex`, verify 8–10 pages including references and
   inspect the rendered pages again. Regenerate the source ZIP to match.
5. Obtain **actual Turnitin similarity and AI-writing reports for the exact final
   PDF**. None are currently supplied. Any later paper change requires new reports.
6. Verify supervisor repository access and the chosen final commit. Create the
   `phase2-final` release/tag for that reviewed version; it has not been created.
7. The group head submits the final PDF, source ZIP, both reports and repo/release
   links by **Sunday 8 November 2026, 11:55 PM PKT**.

Required final names: `Phase2_G2-03_23I-0612_Paper.pdf`,
`Phase2_G2-03_23I-0612_Similarity.pdf`, and
`Phase2_G2-03_23I-0612_AIReport.pdf`. Keep the current `_DRAFT` suffix until review.

The next step is review/submission preparation, not another automatic model run.
