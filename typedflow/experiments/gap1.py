"""Matched-attempt Gap 1 diagnostic (docs/EXPERIMENT_AMENDMENTS.md): G1-U2 versus G1-V2.

Both arms share one cached first generation per (task, model, rep) and then make
exactly one second attempt with the same model and settings. No format repair is
allowed; unparseable output is a failed candidate. The arms differ only in the
feedback block: G1-U2 gets none, G1-V2 gets at most 15 deterministic validator
issues (or an explicit "no errors" report). The first contract-valid candidate in
attempt order is selected, never using the oracle.
"""
from copy import deepcopy
import json

from typedflow.experiments.conditions import fingerprint
from typedflow.experiments.model_io import CapturedLLM
from typedflow.generator.format_repair import try_parse
from typedflow.generator.generator import MAX_ISSUES, PROMPTS, build_prompt
from typedflow.validator import tfsm

NO_FEEDBACK = ""
CLEAN_REPORT = "The static validator found no errors in your previous answer.\n"
UNPARSED = "The static validator could not check your previous answer because it was not valid JSON.\n"


def feedback(report, parsed: bool) -> str:
    """Validator block for G1-V2: deterministic, capped, and free of oracle information."""
    if not parsed:
        return UNPARSED
    if report.valid:
        return CLEAN_REPORT
    return "The static validator rejected it with these issues:\n" + "\n".join(i.render() for i in report.errors[:MAX_ISSUES]) + "\n"


class Gap1Pool:
    """Produce the same plan dict shape as InitialPlanPool for G1-U2/G1-V2."""

    def __init__(self, llm, profile, catalog):
        self.llm, self.profile, self.catalog = llm, profile, catalog
        self.responses = {}  # shared with nobody else: the first call is identical across arms via messages

    def _check(self, spec, task):
        if not isinstance(spec, dict):
            return None
        return tfsm.validate(spec, task, 1, self.catalog)

    def prepare(self, task, condition, rep):
        guided = condition.system == "G1-V2"
        capture = CapturedLLM(self.llm, self.profile, memo=self.responses)
        candidates, texts, reports = [], [], []
        try:
            prompt = build_prompt(task, self.catalog, "tfsm")
            first = capture.complete([{"role": "user", "content": prompt}], "generate", rep).text
            spec1, ok1 = try_parse(first)
            spec1 = spec1 if ok1 and isinstance(spec1, dict) else None
            report1 = self._check(spec1, task)
            block = feedback(report1, spec1 is not None) if guided else NO_FEEDBACK
            second_prompt = ((PROMPTS / "second_attempt.md").read_text().replace("{{ORIGINAL_PROMPT}}", prompt)
                             .replace("{{PREVIOUS}}", json.dumps(spec1) if spec1 is not None else first)
                             .replace("{{FEEDBACK}}", block))
            second = capture.complete([{"role": "user", "content": second_prompt}], "regenerate", rep).text
            spec2, ok2 = try_parse(second)
            spec2 = spec2 if ok2 and isinstance(spec2, dict) else None
            report2 = self._check(spec2, task)
            for version, (spec, report, how) in enumerate([(spec1, report1, "generate"), (spec2, report2, "regenerate")]):
                candidates.append({"version": version, "spec": deepcopy(spec), "created_by": how,
                                   "validation_report": report.model_dump() if report else None})
                reports.append(report)
            chosen = next((i for i, r in enumerate(reports) if r is not None and r.valid), None)
            last = next((r for r in reversed(reports) if r is not None), None)
            plan = {"status": "ok" if chosen is not None else "invalid_plan",
                    "spec": deepcopy(candidates[chosen]["spec"]) if chosen is not None else None,
                    "versions": candidates, "parse_valid": spec1 is not None or spec2 is not None,
                    "contract_valid": chosen is not None,
                    "diagnostic": (reports[chosen] if chosen is not None else last).model_dump() if (chosen is not None or last) else None,
                    "regenerated": True, "error": None, "selected_attempt": chosen}
        except Exception as exc:
            plan = {"status": "provider_error", "spec": None, "versions": [], "parse_valid": False, "contract_valid": False,
                    "diagnostic": None, "regenerated": False, "error": str(exc), "selected_attempt": None}
        plan.update(calls=deepcopy(capture.records), reused=False,
                    initial_plan_id=fingerprint(["gap1", condition.system, task["task_id"], self.profile, rep]))
        return plan
