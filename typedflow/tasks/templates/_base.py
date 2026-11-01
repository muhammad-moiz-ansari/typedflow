"""Shared helpers for task templates and the per-domain task builder."""
from __future__ import annotations

import hashlib
import random
from types import ModuleType

SEED = 4015


def stable_seed(*parts: object) -> int:
    """Process-independent seed from arbitrary parts."""
    h = hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()
    return int(h[:12], 16)


def pick_instances(mod: ModuleType, catalog, n: int = 5) -> list[dict]:
    """Pick ``n`` distinct parameter sets, round-robin across strata, seeded."""
    rng = random.Random(stable_seed(SEED, mod.NAME))
    cands = mod.candidates()
    groups: dict[str, list[dict]] = {}
    for c in cands:
        groups.setdefault(str(mod.stratum(c, catalog)), []).append(c)
    for g in groups.values():
        rng.shuffle(g)
    order = sorted(groups)
    picked: list[dict] = []
    while len(picked) < n and any(groups.values()):
        for k in order:
            if groups[k] and len(picked) < n:
                picked.append(groups[k].pop())
    if len(picked) < n:
        raise ValueError(f"template {mod.NAME}: only {len(picked)} candidates")
    return picked


def build_task(mod: ModuleType, params: dict, idx: int, catalog, infeasible: bool) -> dict:
    """Assemble one task record (CONTEXT 6.4). ``idx`` is 1-based."""
    from typedflow.catalog import store

    allowed = [t for t in mod.ALLOWED if not (infeasible and t == mod.DROP_FOR_INFEASIBLE)]
    store.reset()
    value, effects = mod.solve(params, catalog)
    store.reset()
    task = {
        "task_id": f"{mod.DOMAIN}_{mod.NAME}_{idx:02d}", "domain": mod.DOMAIN,
        "split": "dev" if idx == 1 else "test", "template": mod.NAME,
        "difficulty": mod.DIFFICULTY, "requires_branch": mod.REQUIRES_BRANCH,
        "feasible": not infeasible,
        "objective": mod.OBJECTIVE.format(**params), "inputs": params,
        "allowed_tools": allowed, "output_schema": mod.OUTPUT_SCHEMA,
    }
    if infeasible:
        task.update(expected={"type": "abstain"}, compare={}, expected_side_effects=[])
    else:
        task.update(expected={"type": "answer", "value": value}, compare=mod.COMPARE,
                    expected_side_effects=effects)
    return task
