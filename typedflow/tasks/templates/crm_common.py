"""Helpers shared by CRM templates."""
from typedflow.catalog.registry import load_fixtures

FX = load_fixtures("crm")
DECOY = "get_order_summary"


def emails() -> list[dict]:
    return [{"email": c["email"]} for c in FX["customers"]]
