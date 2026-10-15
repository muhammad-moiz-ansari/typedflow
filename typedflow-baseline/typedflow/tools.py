from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable


class ToolExecutionError(RuntimeError):
    pass


@dataclass(frozen=True)
class ToolSpec:
    name: str
    required_args: tuple[str, ...]
    function: Callable[..., Any]


CATALOG = [
    {"name": "Atlas 14", "category": "laptop", "price": 185000, "ram_gb": 16, "rating": 4.4},
    {"name": "NovaBook", "category": "laptop", "price": 215000, "ram_gb": 32, "rating": 4.6},
    {"name": "StudyLite", "category": "laptop", "price": 145000, "ram_gb": 8, "rating": 4.1},
    {"name": "Vector Pro", "category": "laptop", "price": 198000, "ram_gb": 16, "rating": 4.7},
]


def search_catalog(category: str, max_price: int) -> dict[str, Any]:
    items = [
        item.copy()
        for item in CATALOG
        if item["category"] == category and item["price"] <= int(max_price)
    ]
    return {"items": items, "count": len(items)}


def filter_min_ram(items: list[dict[str, Any]], min_ram_gb: int) -> dict[str, Any]:
    selected = [item for item in items if int(item["ram_gb"]) >= int(min_ram_gb)]
    return {"items": selected, "count": len(selected)}


def rank_items(items: list[dict[str, Any]], key: str) -> dict[str, Any]:
    if key not in {"rating", "price", "ram_gb"}:
        raise ToolExecutionError(f"unsupported ranking key: {key}")
    reverse = key != "price"
    return {"items": sorted(items, key=lambda item: item[key], reverse=reverse)}


def summarize(items: list[dict[str, Any]], limit: int = 3) -> dict[str, Any]:
    chosen = items[: int(limit)]
    text = "; ".join(
        f"{item['name']} (PKR {item['price']}, {item['ram_gb']} GB RAM, rating {item['rating']})"
        for item in chosen
    )
    return {"summary": text, "count": len(chosen)}


def always_fail(query: str) -> dict[str, Any]:
    raise ToolExecutionError(f"simulated provider failure for {query}")


def fallback_reviews(query: str) -> dict[str, Any]:
    return {"summary": f"Cached review summary for {query}", "source": "local-cache"}


def default_registry() -> dict[str, ToolSpec]:
    specs = [
        ToolSpec("search_catalog", ("category", "max_price"), search_catalog),
        ToolSpec("filter_min_ram", ("items", "min_ram_gb"), filter_min_ram),
        ToolSpec("rank_items", ("items", "key"), rank_items),
        ToolSpec("summarize", ("items",), summarize),
        ToolSpec("always_fail", ("query",), always_fail),
        ToolSpec("fallback_reviews", ("query",), fallback_reviews),
    ]
    return {spec.name: spec for spec in specs}
