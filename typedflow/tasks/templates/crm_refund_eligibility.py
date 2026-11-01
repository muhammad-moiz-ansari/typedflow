"""medium + branch: refund within the tier's window? (4-5 calls)."""
from typedflow.tasks.templates.crm_common import FX

NAME, DOMAIN, DIFFICULTY, REQUIRES_BRANCH = "refund_eligibility", "crm", "medium", True
OBJECTIVE = ("Customer {email} asks for a refund on order {order_id}. Decide if it is within "
             "their tier's refund window and, if so, compute the refund amount.")
ALLOWED = ["get_customer", "get_order", "get_order_summary", "get_refund_policy",
           "compute_refund", "make_ineligible_result", "filter_items"]
DROP_FOR_INFEASIBLE = "compute_refund"
OUTPUT_SCHEMA = {"type": "object", "required": ["eligible", "refund_amount"],
                 "properties": {"eligible": {"type": "boolean"},
                                "refund_amount": {"type": "number"}}}
COMPARE = {"eligible": "exact", "refund_amount": "abs_tol:0.01"}


def candidates():
    by_id = {c["customer_id"]: c["email"] for c in FX["customers"]}
    return [{"email": by_id[o["customer_id"]], "order_id": o["order_id"]}
            for o in FX["orders"] if o["status"] == "delivered"]


def solve(p, catalog):
    c = catalog.call("get_customer", email=p["email"])
    o = catalog.call("get_order", order_id=p["order_id"])
    pol = catalog.call("get_refund_policy", tier=c["tier"])
    if o["days_since_delivery"] <= pol["window_days"]:
        r = catalog.call("compute_refund", amount=o["total"], pct=pol["max_refund_pct"])
    else:
        r = catalog.call("make_ineligible_result", reason="outside_window")
    return r, []


def stratum(p, catalog):
    return solve(p, catalog)[0]["eligible"]
