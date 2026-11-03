"""Task-cluster paired bootstrap and exact majority-outcome McNemar test."""
from __future__ import annotations

import math
import random


def _paired(left: list[dict], right: list[dict], metric: str):
    def index(rows):
        values = {}
        for r in rows:
            key = (r["task_id"], r["rep"])
            if key in values:
                raise ValueError(f"duplicate task/repetition: {key}")
            value = r[metric]
            if type(value) not in (int, float, bool) or not math.isfinite(value):
                raise ValueError("metric must be finite numeric")
            values[key] = value
        return values
    a, b = index(left), index(right)
    if not a or a.keys() != b.keys():
        raise ValueError("paired conditions must contain identical nonempty task/repetition keys")
    tasks = sorted({task for task, _ in a})
    clusters = []
    for task in tasks:
        keys = sorted(k for k in a if k[0] == task)
        clusters.append([(a[k], b[k]) for k in keys])
    return clusters


def _quantile(values, probability):
    position = (len(values) - 1) * probability
    low = math.floor(position)
    high = math.ceil(position)
    return values[low] + (values[high] - values[low]) * (position - low)


def paired_bootstrap(left: list[dict], right: list[dict], metric: str,
                     *, resamples: int = 10000, seed: int = 4015) -> dict:
    """Estimate left-minus-right with all reps resampled together per task.

    Input rows are scalar analysis records: task_id, rep, and metric. Callers
    must select a single condition per side before calling this function.
    """
    if resamples < 1:
        raise ValueError("resamples must be positive")
    clusters = _paired(left, right, metric)
    rng = random.Random(seed)
    sums = [sum(a - b for a, b in c) for c in clusters]
    counts = [len(c) for c in clusters]
    estimates = []
    for _ in range(resamples):
        selected = rng.choices(range(len(clusters)), k=len(clusters))
        estimates.append(sum(sums[i] for i in selected) / sum(counts[i] for i in selected))
    estimates.sort()
    return {"difference": sum(sums) / sum(counts),
            "ci_low": _quantile(estimates, .025), "ci_high": _quantile(estimates, .975),
            "tasks": len(clusters), "runs_per_condition": sum(counts),
            "resamples": resamples, "seed": seed}


def mcnemar_majority(left: list[dict], right: list[dict], metric: str) -> dict:
    """Two-sided exact binomial McNemar; requires exactly three binary reps/task."""
    clusters = _paired(left, right, metric)
    left_only = right_only = both = neither = 0
    for cluster in clusters:
        if len(cluster) != 3 or any(x not in (0, 1) for pair in cluster for x in pair):
            raise ValueError("McNemar requires three binary repetitions per task")
        a = sum(x for x, _ in cluster) >= 2
        b = sum(y for _, y in cluster) >= 2
        left_only += a and not b
        right_only += b and not a
        both += a and b
        neither += not a and not b
    discordant = left_only + right_only
    p = min(1.0, 2 * sum(math.comb(discordant, k) for k in range(min(left_only, right_only) + 1))
            / 2 ** discordant) if discordant else 1.0
    return {"left_only": left_only, "right_only": right_only, "both": both,
            "neither": neither, "p_value": p,
            "majority_difference": (left_only - right_only) / len(clusters)}
