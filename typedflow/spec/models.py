"""Pydantic models for the ``tfsm/1`` and ``tfdag/1`` workflow specs."""
from __future__ import annotations

import json
from importlib import resources
from typing import Any, Literal, Union

import jsonschema
from pydantic import BaseModel, ConfigDict, Field

Op = Literal["==", "!=", "<", "<=", ">", ">=", "exists", "not_exists", "len==", "len>", "len<"]
TerminalKind = Literal["success", "failed", "abstained"]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class TypeDecl(BaseModel):
    type: Literal["string", "number", "integer", "boolean", "array", "object"]


class Ref(_Strict):
    ref: str = Field(min_length=1)


class Const(_Strict):
    const: Any


Value = Union[Const, Ref]


class Action(_Strict):
    tool: str
    args: dict[str, Value]
    output_key: str


class Recovery(_Strict):
    retryable: bool = False
    fallback_tool: str | None = None


class Atom(_Strict):
    ref: str
    op: Op
    value: Value | None = None


class All(_Strict):
    all: list["Guard"]


class Any_(_Strict):
    any: list["Guard"]


class Not(_Strict):
    not_: "Guard" = Field(alias="not")

    model_config = ConfigDict(extra="forbid", populate_by_name=True)


Guard = Union[All, Any_, Not, Atom]
All.model_rebuild()
Any_.model_rebuild()
Not.model_rebuild()


class State(_Strict):
    name: str
    description: str | None = None
    terminal: TerminalKind | None = None


class Transition(_Strict):
    id: str
    trigger: str
    source: str
    dest: str
    description: str | None = None
    guard: Guard | None = None
    action: Action | None = None
    recovery: Recovery | None = None


class Limits(_Strict):
    max_visits_per_state: int = 3
    max_steps: int = 30


class TFSM(_Strict):
    spec_version: Literal["tfsm/1"]
    name: str | None = None
    inputs: dict[str, TypeDecl]
    initial: str
    states: list[State]
    transitions: list[Transition]
    output: Ref
    limits: Limits = Limits()


class DagNode(_Strict):
    id: str
    tool: str
    args: dict[str, Value]
    deps: list[str]


class TFDAG(_Strict):
    spec_version: Literal["tfdag/1"]
    inputs: dict[str, TypeDecl]
    nodes: list[DagNode]
    output: Ref


def load_schema(name: Literal["tfsm", "tfdag"]) -> dict[str, Any]:
    """Load the bundled JSON Schema (Draft 2020-12) for ``tfsm`` or ``tfdag``."""
    text = resources.files("typedflow.spec").joinpath(f"{name}_schema.json").read_text()
    return json.loads(text)


def schema_errors(spec: Any, name: Literal["tfsm", "tfdag"]) -> list[jsonschema.ValidationError]:
    """Return JSON Schema violations of ``spec`` (empty list means valid)."""
    validator = jsonschema.Draft202012Validator(load_schema(name))
    return sorted(validator.iter_errors(spec), key=lambda e: list(e.absolute_path))
