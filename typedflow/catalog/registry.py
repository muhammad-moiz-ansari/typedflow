"""Tool registry: Python functions plus JSON-Schema contracts and metadata."""
from __future__ import annotations

import copy
import importlib
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

FIXED_NOW = "2026-11-02T09:00:00+05:00"
_DOMAINS_DIR = Path(__file__).parent / "domains"


@dataclass(frozen=True)
class ToolSpec:
    """A registered tool. ``drift`` = (old, new) top-level output field renamed in revision 2."""

    name: str
    domain: str
    input_schema: dict
    output_schema: dict
    fn: Callable[..., Any]
    alternates: tuple[str, ...] = ()
    side_effect: bool = False
    revision: int = 1
    drift: tuple[str, str] | None = None
    description: str = ""


REGISTRY: dict[str, ToolSpec] = {}


def tool(name: str, domain: str, input_schema: dict, output_schema: dict,
         alternates: list[str] | tuple[str, ...] = (), side_effect: bool = False,
         revision: int = 1, drift: tuple[str, str] | None = None):
    """Decorator registering a deterministic tool function."""

    def deco(fn: Callable[..., Any]) -> Callable[..., Any]:
        REGISTRY[name] = ToolSpec(name, domain, input_schema, output_schema, fn,
                                  tuple(alternates), side_effect, revision, drift,
                                  (fn.__doc__ or "").strip().split("\n")[0])
        return fn

    return deco


def register_alternate(primary: str, alt_name: str) -> None:
    """Register ``alt_name`` with the same contract and behaviour as ``primary``."""
    p = REGISTRY[primary]
    REGISTRY[alt_name] = ToolSpec(alt_name, p.domain, p.input_schema, p.output_schema, p.fn,
                                  (), p.side_effect, p.revision, p.drift,
                                  f"Backup of {primary}. " + p.description)


def load_fixtures(domain: str) -> dict:
    """Load ``domains/<domain>/fixtures.json``."""
    return json.loads((_DOMAINS_DIR / domain / "fixtures.json").read_text())


def apply_drift(spec: ToolSpec, output: Any) -> Any:
    """Return ``output`` converted to the revision-2 shape (renamed field)."""
    if spec.drift and isinstance(output, dict) and spec.drift[0] in output:
        out = dict(output)
        out[spec.drift[1]] = out.pop(spec.drift[0])
        return out
    return output


def drifted_schema(schema: dict, drift: tuple[str, str]) -> dict:
    """Rename one top-level property (and its required entry) in an output schema."""
    old, new = drift
    s = copy.deepcopy(schema)
    if old in s.get("properties", {}):
        s["properties"][new] = s["properties"].pop(old)
    s["required"] = [new if r == old else r for r in s.get("required", [])]
    return s


class Catalog:
    """Read access to registered tools and their contracts."""

    def __init__(self, registry: dict[str, ToolSpec] | None = None):
        self.registry = REGISTRY if registry is None else registry

    def get(self, name: str) -> ToolSpec | None:
        return self.registry.get(name)

    def __contains__(self, name: str) -> bool:
        return name in self.registry

    def describe(self, name: str, revision: int | str = 1) -> dict:
        """Contract of ``name``. ``revision`` 2 (or 'live' mapped by the caller) gives the drifted schema."""
        t = self.registry[name]
        out = t.output_schema
        if str(revision) == "2" and t.drift:
            out = drifted_schema(out, t.drift)
        return {"name": name, "description": t.description, "input_schema": t.input_schema,
                "output_schema": out, "alternates": list(t.alternates),
                "side_effect": t.side_effect}

    def call(self, name: str, **args: Any) -> Any:
        """Call a tool directly (no fault injection)."""
        return self.registry[name].fn(**args)

    def domain_tools(self, domain: str) -> list[str]:
        return sorted(n for n, t in self.registry.items() if t.domain == domain)


def load_domains(domains: tuple[str, ...] = ("common", "crm", "product", "toy_weather")) -> Catalog:
    """Import domain modules (registering their tools) and return a Catalog."""
    for d in domains:
        if d == "common":
            importlib.import_module("typedflow.catalog.common")
        elif (_DOMAINS_DIR / d / "tools.py").exists():
            importlib.import_module(f"typedflow.catalog.domains.{d}.tools")
    return Catalog()
