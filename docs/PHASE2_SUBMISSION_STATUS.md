# Phase 2 submission audit â€” 7 November 2026

Source: supplied seven-page Phase 2 brief. Deadline: **Sunday, 8 November 2026, 11:55 PM PKT**, not 11:59. The user reports updated permission for AI assistance; drafting proceeds under that permission. Actual Turnitin reports must still cover the exact final PDF.

## Requirement-to-evidence map

Course E1â€“E6 are categories, not similarly named historical implementation gates.

| Requirement | Evidence now | Remaining |
| --- | --- | --- |
| E1 simpler baseline | Real M0/M1 Sherpa controls, 15 dev tasks at both rates | Frozen same-task TF comparison and repeated held-out results |
| E2 base paper | Official S0/S1 prompts and unchanged WorfEval on all 200 tasks | 4B blocked by four provider errors; one repetition only |
| E3 proposed system | End-to-end generation/runtime/recovery and real dev trajectories | Complete frozen held-out evaluation; poor local generation remains |
| E4 per-gap experiments | Generation grids, recovery/cap pilots and controlled checks | Live valid patch unproven; no demonstrated success-cost frontier |
| E5 ablation | Six-row dev pilot and matched controls implemented | Adequate one-component-at-a-time evaluation with repeats |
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
