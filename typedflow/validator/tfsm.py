"""Static validator for ``tfsm/1`` specs (structure and graph checks V001-V033)."""
from __future__ import annotations

from collections import defaultdict, deque
from typing import Any

from typedflow.catalog.registry import Catalog
from typedflow.spec.models import schema_errors
from typedflow.validator.hints import output_hint, schema_hint
from typedflow.validator.codes import Issue, ValidationReport
from typedflow.validator.common import check_tool_call, resolve_in_schemas
from typedflow.validator.dataflow import definite_assignment
from typedflow.validator.types import compatible, json_type


def _ptr(*parts: Any) -> str:
    return "".join("/" + str(p).replace("~", "~0").replace("/", "~1") for p in parts)


def _tarjan(nodes: list[str], adj: dict[str, list[str]]) -> list[list[str]]:
    """Strongly connected components (iterative Tarjan)."""
    index: dict[str, int] = {}
    low: dict[str, int] = {}
    on_stack: set[str] = set()
    stack: list[str] = []
    sccs: list[list[str]] = []
    counter = 0
    for root in nodes:
        if root in index:
            continue
        work = [(root, 0)]
        while work:
            v, i = work.pop()
            if i == 0:
                index[v] = low[v] = counter
                counter += 1
                stack.append(v)
                on_stack.add(v)
            recursed = False
            for j in range(i, len(adj[v])):
                w = adj[v][j]
                if w not in index:
                    work.append((v, j + 1))
                    work.append((w, 0))
                    recursed = True
                    break
                if w in on_stack:
                    low[v] = min(low[v], index[w])
            if recursed:
                continue
            if low[v] == index[v]:
                comp = []
                while True:
                    w = stack.pop()
                    on_stack.discard(w)
                    comp.append(w)
                    if w == v:
                        break
                sccs.append(comp)
            if work:
                parent = work[-1][0]
                low[parent] = min(low[parent], low[v])
    return sccs


def validate(spec: Any, task: dict | None = None, catalog_revision: Any = 1,
             catalog: Catalog | None = None) -> ValidationReport:
    """Validate a tfsm/1 spec.

    Structural checks (V001-V033, V070) always run. Tool/dataflow/type checks
    (V040-V060) run when ``task`` is given. ``catalog_revision`` selects the
    contract revision (1 = declared, 2 = drifted).
    """
    errors: list[Issue] = []

    def err(code: str, ptr: str, msg: str, hint: str) -> None:
        errors.append(Issue(code=code, json_pointer=ptr, message=msg, hint=hint))

    # V001: JSON Schema. Graph checks need a structurally sound spec.
    if not isinstance(spec, dict):
        err("V001", "", "spec is not a JSON object", "Return a single JSON object.")
        return ValidationReport(valid=False, errors=errors)
    for e in schema_errors(spec, "tfsm"):
        err("V001", _ptr(*e.absolute_path), e.message[:200],
            schema_hint(_ptr(*e.absolute_path), "tfsm/1"))
    if errors:
        return ValidationReport(valid=False, errors=errors)

    states: list[dict] = spec["states"]
    transitions: list[dict] = spec["transitions"]

    # V010 unique state names
    seen: set[str] = set()
    for i, s in enumerate(states):
        if s["name"] in seen:
            err("V010", _ptr("states", i, "name"), f"duplicate state name '{s['name']}'",
                "Give every state a unique name.")
        seen.add(s["name"])
    terminal = {s["name"]: s.get("terminal") for s in states}
    names = set(terminal)

    # V011 initial
    initial = spec["initial"]
    if initial not in names:
        err("V011", "/initial", f"initial state '{initial}' does not exist",
            "Set 'initial' to the name of a declared state.")
    elif terminal[initial]:
        err("V011", "/initial", f"initial state '{initial}' is terminal",
            "The initial state must be non-terminal.")

    # V012 endpoints, V013 trigger unique per source, V014 id unique
    ids: set[str] = set()
    trig: set[tuple[str, str]] = set()
    for i, t in enumerate(transitions):
        for end in ("source", "dest"):
            if t[end] not in names:
                err("V012", _ptr("transitions", i, end),
                    f"transition '{t['id']}' {end} '{t[end]}' is not a declared state",
                    "Use only declared state names as source/dest.")
        if t["id"] in ids:
            err("V014", _ptr("transitions", i, "id"), f"duplicate transition id '{t['id']}'",
                "Give every transition a unique id.")
        ids.add(t["id"])
        key = (t["source"], t["trigger"])
        if key in trig:
            err("V013", _ptr("transitions", i, "trigger"),
                f"trigger '{t['trigger']}' used twice from state '{t['source']}'",
                "Use a distinct trigger for each outgoing transition of a state.")
        trig.add(key)

    # V020 success terminal
    # (A spec with an 'abstained' terminal is a valid abstention plan, see CONTEXT 8.4.)
    if "success" not in terminal.values() and "abstained" not in terminal.values():
        err("V020", "/states", "no state has terminal 'success'",
            "Add at least one terminal state with terminal='success'.")

    out: dict[str, list[int]] = defaultdict(list)
    for i, t in enumerate(transitions):
        out[t["source"]].append(i)

    # V021 terminals have no outgoing; V022 non-terminals have >=1 outgoing
    for i, s in enumerate(states):
        n = s["name"]
        if s.get("terminal") and out.get(n):
            err("V021", _ptr("states", i), f"terminal state '{n}' has outgoing transitions",
                "Remove outgoing transitions from terminal states.")
        if not s.get("terminal") and not out.get(n):
            err("V022", _ptr("states", i), f"non-terminal state '{n}' has no outgoing transition",
                "Add an outgoing transition or mark the state terminal.")

    # Graph checks use only edges whose endpoints exist.
    adj: dict[str, list[str]] = {n: [] for n in names}
    radj: dict[str, list[str]] = {n: [] for n in names}
    for t in transitions:
        if t["source"] in names and t["dest"] in names:
            adj[t["source"]].append(t["dest"])
            radj[t["dest"]].append(t["source"])

    reachable: set[str] = set()
    if initial in names:
        q = deque([initial])
        reachable.add(initial)
        while q:
            for w in adj[q.popleft()]:
                if w not in reachable:
                    reachable.add(w)
                    q.append(w)
        # V030
        for i, s in enumerate(states):
            if s["name"] not in reachable:
                err("V030", _ptr("states", i), f"state '{s['name']}' is unreachable from initial",
                    "Connect the state with a transition or remove it.")

    # V031 no trap states
    can_finish = {n for n in names if terminal[n]}
    q = deque(can_finish)
    while q:
        for w in radj[q.popleft()]:
            if w not in can_finish:
                can_finish.add(w)
                q.append(w)
    for i, s in enumerate(states):
        n = s["name"]
        if n in reachable and not terminal[n] and n not in can_finish:
            err("V031", _ptr("states", i), f"no terminal state is reachable from '{n}'",
                "Add a path from this state to a terminal state.")

    # V032 unconditional infinite loops
    for comp in _tarjan(sorted(names), adj):
        cs = set(comp)
        internal = [t for t in transitions if t["source"] in cs and t["dest"] in cs
                    and t["source"] in names and t["dest"] in names]
        if not internal:
            continue
        leaves = any(t["source"] in cs and t["dest"] not in cs and t["dest"] in names
                     for t in transitions)
        guarded = any(t.get("guard") is not None for t in internal)
        if not leaves or not guarded:
            err("V032", "/transitions",
                f"loop over states {sorted(cs)} may never terminate"
                + ("" if leaves else " (no exit edge)") + ("" if guarded else " (no guarded edge)"),
                "Give the loop a guarded edge and an edge leaving it.")

    # V033 shadowed transitions
    for n, idxs in out.items():
        for pos, i in enumerate(idxs[:-1]):
            if transitions[i].get("guard") is None:
                err("V033", _ptr("transitions", i),
                    f"unguarded transition '{transitions[i]['id']}' shadows later transitions of '{n}'",
                    "Move unguarded transitions to the end of the state's outgoing list.")

    # V070 limits
    lim = spec.get("limits", {})
    v, st = lim.get("max_visits_per_state", 3), lim.get("max_steps", 30)
    if not 1 <= v <= 10:
        err("V070", "/limits/max_visits_per_state", f"max_visits_per_state={v} outside 1..10",
            "Use a value between 1 and 10.")
    if not 1 <= st <= 60:
        err("V070", "/limits/max_steps", f"max_steps={st} outside 1..60",
            "Use a value between 1 and 60.")

    graph_ok = not ({"V010", "V011", "V012", "V013", "V014"} & {e.code for e in errors})
    if task is not None and graph_ok:
        errors.extend(_semantic(spec, task, catalog or _default_catalog(), catalog_revision))
    return ValidationReport(valid=not errors, errors=errors)


def _default_catalog() -> Catalog:
    from typedflow.catalog.registry import load_domains

    return load_domains()


def _guard_atoms(g: Any, ptr: str):
    """Yield (pointer, atom) for every atom in a guard tree."""
    if "all" in g or "any" in g:
        key = "all" if "all" in g else "any"
        for i, sub in enumerate(g[key]):
            yield from _guard_atoms(sub, f"{ptr}/{key}/{i}")
    elif "not" in g:
        yield from _guard_atoms(g["not"], f"{ptr}/not")
    else:
        yield ptr, g


def _semantic(spec: dict, task: dict, catalog: Catalog, rev: Any) -> list[Issue]:
    """V040-V060: tools, args, definite assignment, paths, types, guards, output."""
    out: list[Issue] = []
    IN = definite_assignment(spec)
    producers: dict[str, list[dict]] = {}
    for t in spec["transitions"]:
        a = t.get("action")
        if a and a["tool"] in catalog:
            producers.setdefault(a["output_key"], []).append(
                catalog.describe(a["tool"], rev)["output_schema"])
        elif a:
            producers.setdefault(a["output_key"], [])
    inputs = spec["inputs"]

    def resolver(assigned):
        return lambda ref: resolve_in_schemas(ref, producers, inputs, assigned)

    for i, t in enumerate(spec["transitions"]):
        tp = f"/transitions/{i}"
        assigned = IN[t["source"]]
        if t.get("action"):
            a = t["action"]
            out.extend(check_tool_call(a["tool"], a["args"], f"{tp}/action", task, catalog,
                                       rev, resolver(assigned)))
        if t.get("guard"):
            for gp, atom in _guard_atoms(t["guard"], f"{tp}/guard"):
                out.extend(_check_atom(atom, gp, resolver(assigned), resolver(None)))

    # V060: output on every success terminal
    osch = task.get("output_schema")
    for i, s in enumerate(spec["states"]):
        if s.get("terminal") != "success":
            continue
        schemas, code, msg = resolve_in_schemas(spec["output"]["ref"], producers, inputs, IN[s["name"]])
        if code:
            out.append(Issue(code="V060", json_pointer="/output",
                             message=f"output at success state '{s['name']}': {msg}",
                             hint=("The output ref must be assigned on every path to each success state: give the step "
                                       "that produces the answer the SAME output_key in every branch that reaches it.")))
            continue
        for sch in schemas:
            if osch:
                ok, why = compatible(sch, osch)
                if not ok:
                    out.append(Issue(code="V060", json_pointer="/output",
                                     message=f"output is incompatible with task.output_schema: {why}",
                                     hint=output_hint(osch, "result", producers)))
                    break
    return out


_ORDER_OPS = {"<", "<=", ">", ">="}


def _check_atom(atom: dict, ptr: str, res_assigned, res_any) -> list[Issue]:
    """V050 for one guard atom (plus V045-V048 on its refs)."""
    out: list[Issue] = []
    op = atom["op"]

    def bad(code, msg, hint="Fix the guard."):
        out.append(Issue(code=code, json_pointer=ptr, message=msg, hint=hint))

    # exists/not_exists only need the root to exist; they may probe unassigned keys.
    schemas, code, msg = (res_any if op in ("exists", "not_exists") else res_assigned)(atom["ref"])
    if code:
        bad("V050" if code != "V045" else "V045", f"guard: {msg}",
            "Guards may only reference assigned keys and declared fields.")
        return out
    if op in ("exists", "not_exists"):
        return out
    val = atom.get("value")
    if val is None:
        bad("V050", f"guard op '{op}' needs a value", "Add a 'value'.")
        return out
    left = {s.get("type") for s in schemas if s}
    if "const" in val:
        rtypes = {json_type(val["const"])}
    else:
        rs, code, msg = res_assigned(val["ref"])
        if code:
            bad("V050", f"guard value: {msg}", "Reference only assigned keys.")
            return out
        rtypes = {s.get("type") for s in rs if s}
    nums = {"number", "integer"}
    if op in _ORDER_OPS:
        if not (left <= nums and rtypes <= nums):
            bad("V050", f"ordering op '{op}' needs numeric operands (got {sorted(map(str, left))} vs {sorted(map(str, rtypes))})",
                "Use numeric operands with <, <=, >, >=.")
    elif op.startswith("len"):
        if not left <= {"array", "string"}:
            bad("V050", f"'{op}' needs an array or string (got {sorted(map(str, left))})",
                "Apply len ops to an array or string.")
        if not rtypes <= {"integer"}:
            bad("V050", f"'{op}' needs an integer value", "Compare against an integer.")
    else:  # == / !=
        norm = lambda ts: {"number" if t in nums else t for t in ts}
        if len(norm(left) | norm(rtypes)) != 1:
            bad("V050", f"'{op}' compares different types ({sorted(map(str, left))} vs {sorted(map(str, rtypes))})",
                "Compare values of the same primitive type.")
    return out
