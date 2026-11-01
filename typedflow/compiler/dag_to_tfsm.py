"""Compile a tfdag/1 spec into a linear tfsm/1 spec (CONTEXT 5.2)."""
from __future__ import annotations

from typing import Any

from typedflow.validator.tfdag import topo_order


def dag_to_tfsm(dag: dict[str, Any], name: str = "dag") -> dict[str, Any]:
    """Nodes in stable topological order; node k becomes transition s_k -> s_{k+1}.

    ``output_key`` is the node id, so DAG refs (``n1.field``) work unchanged.
    Raises ValueError for cyclic graphs or unknown dependencies.
    """
    order = topo_order(dag["nodes"])
    if order is None:
        raise ValueError("DAG is cyclic or has unknown dependencies")
    byid = {n["id"]: n for n in dag["nodes"]}
    n = len(order)
    states = [{"name": f"s{k}"} for k in range(n)] + [{"name": "done", "terminal": "success"}]
    trs = []
    for k, nid in enumerate(order):
        node = byid[nid]
        trs.append({"id": f"t_{nid}", "trigger": f"run_{nid}", "source": f"s{k}",
                    "dest": f"s{k + 1}" if k + 1 < n else "done",
                    "action": {"tool": node["tool"], "args": node["args"], "output_key": nid}})
    if n == 0:
        states = [{"name": "s0"}, {"name": "done", "terminal": "success"}]
    return {"spec_version": "tfsm/1", "name": name, "inputs": dag["inputs"], "initial": "s0",
            "states": states, "transitions": trs, "output": dag["output"],
            "limits": {"max_visits_per_state": 3, "max_steps": max(1, min(60, n + 5))}}
