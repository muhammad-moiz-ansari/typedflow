"""Spec generation: prompt -> parse (+1 format repair) -> validate (+1 guided regeneration)."""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from typedflow.catalog.registry import Catalog, load_domains
from typedflow.compiler.dag_to_tfsm import dag_to_tfsm
from typedflow.generator.examples import EXAMPLES
from typedflow.generator.format_repair import try_parse
from typedflow.generator.llm_protocol import LLM, LLMResult
from typedflow.validator import tfdag, tfsm
from typedflow.validator.codes import ValidationReport

PROMPTS = Path(__file__).parent / "prompts"
MAX_ISSUES = 15


def _read(name: str) -> str:
    return (PROMPTS / name).read_text()


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def render_task(task: dict, catalog: Catalog) -> str:
    """Task block: objective, inputs with types, allowed tools with full schemas, output schema."""
    tools = [catalog.describe(t) for t in task["allowed_tools"] if t in catalog]
    lines = [f"Objective: {task['objective']}",
             "Inputs: " + json.dumps({k: _tname(v) for k, v in task.get("inputs", {}).items()}),
             "Allowed tools (use only these):"]
    for t in tools:
        lines.append(f"- {t['name']}: {t['description']}\n  input_schema: {json.dumps(t['input_schema'])}"
                     f"\n  output_schema: {json.dumps(t['output_schema'])}")
    lines.append("Output schema: " + json.dumps(task["output_schema"]))
    return "\n".join(lines)


def _tname(v: Any) -> str:
    from typedflow.validator.types import json_type

    return json_type(v)


def render_examples(representation: str) -> str:
    toy = load_domains(("toy_weather",))
    parts = []
    for i, (task, spec) in enumerate(EXAMPLES[representation], 1):
        parts.append(f"### Example {i}\n{render_task(task, toy)}\n\nAnswer:\n{json.dumps(spec)}")
    return "\n\n".join(parts)


def build_prompt(task: dict, catalog: Catalog, representation: str = "tfsm",
                 template: str | None = None) -> str:
    """Fill the prompt template (default ``generate_<representation>.md``)."""
    text = _read(template or f"generate_{representation}.md")
    return (text.replace("{{EXAMPLES}}", render_examples(representation))
                .replace("{{TASK}}", render_task(task, catalog)))


@dataclass
class LLMCall:
    purpose: str
    in_tokens: int
    out_tokens: int
    latency_ms: float


@dataclass
class GenerationResult:
    """Outcome of generating (and optionally validating) a plan for one task/rep."""

    status: str  # ok | invalid_plan | parse_failure
    spec: dict | None
    representation: str
    versions: list[dict] = field(default_factory=list)  # {version, spec, validation_report, created_by}
    calls: list[LLMCall] = field(default_factory=list)
    prompt_sha256: dict[str, str] = field(default_factory=dict)
    parsed: bool = False
    regenerated: bool = False
    abstains: bool = False

    @property
    def valid(self) -> bool:
        return self.status == "ok"

    def tfsm_spec(self) -> dict | None:
        """The spec as tfsm/1 (DAGs are compiled; both run through the same executor)."""
        if self.spec is None:
            return None
        return dag_to_tfsm(self.spec) if self.representation == "tfdag" else self.spec


def is_abstention(spec: dict | None) -> bool:
    """True if the plan goes straight from the initial state to an abstained terminal."""
    if not spec:
        return False
    if spec.get("spec_version") == "tfdag/1":
        return spec.get("nodes") == []
    term = {s["name"]: s.get("terminal") for s in spec.get("states", [])}
    outs = [t for t in spec.get("transitions", []) if t["source"] == spec.get("initial")]
    return bool(outs) and all(term.get(t["dest"]) == "abstained" for t in outs)


class Generator:
    """Generate -> validate -> (one guided regeneration)."""

    def __init__(self, llm: LLM, catalog: Catalog | None = None, representation: str = "tfsm",
                 validate: bool = True, template: str | None = None, catalog_revision: int = 1):
        self.llm, self.catalog = llm, catalog or load_domains()
        self.rep_name, self.do_validate, self.template = representation, validate, template
        self.revision = catalog_revision
        self._mod = tfdag if representation == "tfdag" else tfsm

    def _call(self, res: GenerationResult, prompt: str, purpose: str, rep: int) -> str:
        r: LLMResult = self.llm.complete([{"role": "user", "content": prompt}], purpose, rep)
        res.calls.append(LLMCall(purpose, r.in_tokens, r.out_tokens, r.latency_ms))
        res.prompt_sha256.setdefault(purpose, sha256(prompt))
        return r.text

    def _parse(self, res: GenerationResult, text: str, rep: int) -> Any:
        spec, ok = try_parse(text)
        if not ok:
            fixed = self._call(res, _read("format_repair.md").replace("{{BAD_OUTPUT}}", text),
                               "format_repair", rep)
            spec, ok = try_parse(fixed)
        return spec if ok else None

    def _check(self, spec: Any, task: dict) -> ValidationReport:
        return self._mod.validate(spec, task, self.revision, self.catalog)

    def generate(self, task: dict, rep: int = 0) -> GenerationResult:
        """Produce a plan. ``status``: ok | invalid_plan | parse_failure."""
        res = GenerationResult(status="parse_failure", spec=None, representation=self.rep_name)
        prompt = build_prompt(task, self.catalog, self.rep_name, self.template)
        spec = self._parse(res, self._call(res, prompt, "generate", rep), rep)
        if spec is None or not isinstance(spec, dict):
            return res
        res.parsed = True
        report = self._check(spec, task) if self.do_validate else None
        res.versions.append({"version": 0, "spec": spec, "created_by": "generate",
                             "validation_report": report.model_dump() if report else None})
        if report is None or report.valid:
            res.status, res.spec = "ok", spec
            res.abstains = is_abstention(spec)
            return res
        # one guided regeneration
        issues = "\n".join(i.render() for i in report.errors[:MAX_ISSUES])
        rprompt = (_read("regenerate.md").replace("{{ORIGINAL_PROMPT}}", prompt)
                   .replace("{{INVALID_SPEC}}", json.dumps(spec))
                   .replace("{{ISSUES}}", issues))
        res.regenerated = True
        spec2 = self._parse(res, self._call(res, rprompt, "regenerate", rep), rep)
        if isinstance(spec2, dict):
            report2 = self._check(spec2, task)
            res.versions.append({"version": 1, "spec": spec2, "created_by": "regenerate",
                                 "validation_report": report2.model_dump()})
            if report2.valid:
                res.status, res.spec = "ok", spec2
                res.abstains = is_abstention(spec2)
                return res
        res.status = "invalid_plan"
        return res
