# Phase 2 submission audit â€” 7 November 2026

## Final paper preparation complete — 8 November 2026

The final 10-page PDF and matching source ZIP are rebuilt and numerically checked. Mean/sample SD, two full-TF success examples and conditional X1 patch evidence are included. See docs/HANDOFF_RAAHIM_20261108.md (or the same filename within docs) for the current next steps. Actual Turnitin similarity/AI reports, supervisor-access confirmation and group-head submission remain. Historical pending notes below are superseded where contradicted by the final handoff.


Source: supplied seven-page Phase 2 brief. Deadline: **Sunday, 8 November 2026, 11:55 PM PKT**, not 11:59. The user reports updated permission for AI assistance; drafting proceeds under that permission. Actual Turnitin reports must still cover the exact final PDF.

## 8 November update

Further held-out runs were added on the unchanged freeze: repetitions 1 and 2 of the 15-task design (`results/heldout_rep1_20261108`, `results/heldout_rep2_20261108`) and the LangGraph R-L baseline for three repetitions (`results/heldout_rl_20261108`, `results/heldout_rl_reps_20261108`: 4/15 at rate 0 and 2/15 at .25 every time). Full TF passes 0, 1 and 1 of 15 at each rate (always `scheduling_local_time_02`); in repetition 1 that plan met an injected fault, recovered by a deterministic retry (not a model patch) and passed. The three-repeat design is complete for the 15-task subset; the other 45 test tasks were run once per model (`results/heldout_rest45_4b_20261108`, `results/heldout_rest45_8b_20261108`; 60-task totals in `results/final_stats_20261108`; LangGraph not run on them). The Qwen3 8B model was run for three repetitions on all grids (generation, recovery, ablation, caps, manual controls; no recovery pass) (8192-context trial profile; repetitions 1 and 2 reproduce repetition 0 exactly) on the same 15 tasks: validated DAG 8/15, unvalidated DAG 5/15, all recovery systems including full TF 0/15 (`results/heldout_8b_20261108`). The paper source and README are updated; the PDF must be rebuilt and Turnitin re-run.

## Completed deadline-reduced evaluation update

The approved 1,350-row plan was reduced first to 450, then to **420 Qwen-only observations**. All 15 predeclared tasks remain. g1/g2/abl/g3 and M0/M1 controls are complete; held-out R-L and two extra repetitions are omitted. All 420 replay with zero fresh inference. The generated records have zero contract errors and 40 retained experiment-invalid observations. No paid DeepSeek inference occurred. The updated eight-page IEEE draft now includes the held-out results. Historical requirement/plan descriptions below predate this completion; repeated/full-coverage and effectiveness limitations remain.

Full TF solves 0/15 at either rate, while manual controls solve 15/15 fault-free. This is a negative model result, not completed gap resolution. The paper must retain the narrow scope and unresolved live repair claims. Final review, supervisor-feedback confirmation, Turnitin, final release and submission remain.

## Requirement-to-evidence map

Course E1â€“E6 are categories, not similarly named historical implementation gates.

| Requirement | Evidence now | Remaining |
| --- | --- | --- |
| E1 simpler baseline | Dev and frozen 15-task held-out M0/M1 controls at both rates | Three repetitions/full test coverage; held-out R-L omitted |
| E2 base paper | Official S0/S1 prompts and unchanged WorfEval on all 200 tasks | 4B blocked by four provider errors; one repetition only |
| E3 proposed system | End-to-end implementation and completed reduced frozen study | Full TF 0/15 held-out; larger/repeated coverage and effectiveness remain unresolved |
| E4 per-gap experiments | Generation grids, recovery/cap pilots and controlled checks | Live valid patch unproven; no demonstrated success-cost frontier |
| E5 ablation | Dev pilot plus 30 held-out removal observations | Repetitions and stronger empirical evidence remain missing |
| E6 efficiency/reliability | Calls/tokens/tools/latency/errors, budgets and guards | Consolidated final estimates, repeat variability and fair cost comparison |
| Failure analysis | Raw validation/provider/runtime/oracle failures | Reviewed category frequencies, two success and two failure trajectories; repeating one successful task is not two independent cases |
| Gap-resolution table | README and evidence bundle | Synchronize paper; do not claim full resolution |
| Repository | Pinned runtime, scripts, source/cache identities, PR #6 | Reviewed final integration, supervisor access, phase2-final release |
| Paper | Evidence tables/drafting inputs | 8â€“10 IEEE/ACM two-column pages, all sections, 25â€“30 verified DOI/official-URL references |
| Turnitin | No reports produced | Real similarity and AI-writing reports for final paper |
| Phase 1 feedback | Revised report/corrections retained | Confirm any additional supervisor feedback outside repo |

## Remaining experiment decisions

The original 9,000-plus-row executable grid is not a credible deadline plan: measured timings imply many hours to days. Track A was reduced with authorization; one repetition remains a limitation rather than compliance with the three-repeat rule.

Before held-out inference, settle F1â€“F5 and freeze code/config/data/model identities. Preserve unsupported drift as invalid; do not resample after outcomes. Retain planned recovery rates unless the team records a reduction. Secondary context changes require a versioned amendment. No test feedback may change prompts, models or thresholds.

A practical deadline alternative is a predeclared reduced executable evaluation with three independent seeds, covering all three domains and selected gap controls, alongside the existing full 200-task Track A point estimates. Fix task IDs, systems, rates and budgets before test outcomes. Report omitted conditions and narrower claims. This audit does not approve or launch a new grid. A smaller grid cannot establish learned repair if proposals remain invalid.

The concrete [reduction proposal](../submission/heldout_reduction_proposal.json)
selects the lexicographically first held-out task ID per domain/template, without
filtering on expected answers or feasibility: 15 tasks, all 15 templates, three
seeds. Primary-only g1/g2/base/abl/g3 totals 1,350 observations. It retains the
existing invalid-drift, schedule, cap-zero and distinct cap-ten policies, while
reducing task coverage, fault rates and secondary executable coverage. A rough
2–5-hour model-time scenario plus cooling is provisional, not a measured promise.
No held-out inference has started and this proposal is not an approved freeze.

## Assembly order

1. Regenerate evidence tables and review representative trajectories.
2. Draft paper with clear dev/held-out and reproduced/published distinctions; include negative findings.
3. Review E1â€“E6 coverage. If more experiments are infeasible, report partial evaluation honestly.
4. Compile and visually verify paper; verify member emails and references; package sources.
5. Obtain both Turnitin reports. If paper changes, regenerate reports.
6. Integrate reviewed code and create phase2-final; verify supervisor access and links. No unauthorized main merge.
7. Group head submits paper, source ZIP, reports and links before 11:55 PM PKT.

Required filenames:

- Phase2_G2-03_23I-0612_Paper.pdf
- Phase2_G2-03_23I-0612_Similarity.pdf
- Phase2_G2-03_23I-0612_AIReport.pdf

Member names/rolls are verified from the revised Phase 1 report. Emails follow the group head-confirmed roll pattern: i230612@isb.nu.edu.pk, i230820@isb.nu.edu.pk and i230523@isb.nu.edu.pk. The supplied Phase 2 brief does not require slides/video.

## Conclusion

Implementation is substantially complete. Research submission is incomplete: frozen repeated held-out gap evaluation, successful live model repair, final paper, Turnitin and release remain unresolved. The brief accepts negative findings; missing evaluation still affects its rubric. Exact replay proves record reproducibility, not independent model repetition.

## Remaining work (assigned to Raahim)
See `docs/HANDOFF_RAAHIM_20261108.md`: verify the paper numbers, build the PDF (8-10 pages), Turnitin and AI-writing reports on the final PDF, `phase2-final` tag, submission by 11:55 PM PKT Sunday 8 Nov 2026. All experiments are finished.
