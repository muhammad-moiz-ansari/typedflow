"""Static validator for ``tfdag/1`` specs."""
from __future__ import annotations

import heapq
from typing import Any

from typedflow.catalog.registry import Catalog
from typedflow.spec.models import schema_errors
from typedflow.validator.hints import output_hint, schema_hint
from typedflow.validator.codes import Issue, ValidationReport
from typedflow.validator.common import check_tool_call, resolve_in_schemas
from typedflow.validator.types import compatible


def topo_order(nodes: list[dict]) -> list[str] | None:
    """Stable topological order (Kahn, ties broken by id). None if cyclic/unknown deps."""
    ids = {n["id"] for n in nodes}
    indeg = {n["id"]: 0 for n in nodes}
    children: dict[str, list[str]] = {i: [] for i in ids}
    for n in nodes:
        for d in set(n["deps"]):
            if d not in ids:
                return None
            indeg[n["id"]] += 1
            children[d].append(n["id"])
    heap = [i for i, d in indeg.items() if d == 0]
    heapq.heapify(heap)
    order = []
    while heap:
        i = heapq.heappop(heap)
        order.append(i)
        for c in children[i]:
            indeg[c] -= 1
            if indeg[c] == 0:
                heapq.heappush(heap, c)
    return order if len(order) == len(ids) else None


def _ancestors(nodes: dict[str, dict]) -> dict[str, set[str]]:
    memo: dict[str, set[str]] = {}

    def go(i: str) -> set[str]:
        if i not in memo:
            memo[i] = set()
            for d in nodes[i]["deps"]:
                if d in nodes:
                    memo[i] |= {d} | go(d)
        return memo[i]

    for i in nodes:
        go(i)
    return memo


def validate(spec: Any, task: dict | None = None, catalog_revision: Any = 1,
             catalog: Catalog | None = None) -> ValidationReport:
    """Validate a tfdag/1 spec (V001, V010, V012, V032 for cycles, V040-V048, V060)."""
    errors: list[Issue] = []

    def err(code, ptr, msg, hint):
        errors.append(Issue(code=code, json_pointer=ptr, message=msg, hint=hint))

    if not isinstance(spec, dict):
        err("V001", "", "spec is not a JSON object", "Return a single JSON object.")
        return ValidationReport(valid=False, errors=errors)
    for e in schema_errors(spec, "tfdag"):
        ptr = "".join(f"/{p}" for p in e.absolute_path)
        err("V001", ptr, e.message[:200], schema_hint(ptr, "tfdag/1"))
    if errors:
        return ValidationReport(valid=False, errors=errors)

    nodes = spec["nodes"]
    ids: set[str] = set()
    for i, n in enumerate(nodes):
        if n["id"] in ids:
            err("V010", f"/nodes/{i}/id", f"duplicate node id '{n['id']}'", "Use unique node ids.")
        ids.add(n["id"])
    for i, n in enumerate(nodes):
        for d in n["deps"]:
            if d not in ids:
                err("V012", f"/nodes/{i}/deps", f"node '{n['id']}' depends on unknown node '{d}'",
                    "Depend only on declared node ids.")
    if not errors and topo_order(nodes) is None:
        err("V032", "/nodes", "dependency graph has a cycle", "Make the dependencies acyclic.")
    if errors or task is None or not nodes:  # empty DAG = abstention plan
        return ValidationReport(valid=not errors, errors=errors)

    from typedflow.catalog.registry import load_domains

    catalog = catalog or load_domains()
    byid = {n["id"]: n for n in nodes}
    anc = _ancestors(byid)
    inputs = spec["inputs"]
    producers = {n["id"]: [catalog.describe(n["tool"], catalog_revision)["output_schema"]]
                 for n in nodes if n["tool"] in catalog}
    for i, n in enumerate(nodes):
        allowed = anc[n["id"]]

        def resolver(ref, allowed=allowed, n=n):
            root = ref.split(".")[0]
            if root != "input" and root not in allowed:
                code = "V045" if root not in byid else "V046"
                return [], code, (f"ref '{ref}' must point to an input or a transitive dependency "
                                  f"of '{n['id']}'")
            return resolve_in_schemas(ref, producers, inputs, None)

        errors.extend(check_tool_call(n["tool"], n["args"], f"/nodes/{i}", task, catalog,
                                      catalog_revision, resolver))
    schemas, code, msg = resolve_in_schemas(spec["output"]["ref"], producers, inputs, None)
    if code:
        err("V060", "/output", f"output: {msg}", "Reference an existing node output.")
    elif task.get("output_schema"):
        for s in schemas:
            ok, why = compatible(s, task["output_schema"])
            if not ok:
                err("V060", "/output", f"output is incompatible with task.output_schema: {why}",
                    output_hint(task["output_schema"], "n3", producers))
    return ValidationReport(valid=not errors, errors=errors)
