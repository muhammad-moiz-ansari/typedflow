"""hard: details of the customer's highest-value delivered order (7 calls)."""
from typedflow.tasks.templates.crm_common import emails

NAME, DOMAIN, DIFFICULTY, REQUIRES_BRANCH = "top_order", "crm", "hard", False
OBJECTIVE = ("Find the highest-value delivered order of the customer with email {email} "
             "and return that order's details.")
ALLOWED = ["get_customer", "list_orders", "filter_items", "sort_items", "take_top", "pluck",
           "get_order", "sum_field", "count_items", "get_order_summary"]
DROP_FOR_INFEASIBLE = "get_order"
OUTPUT_SCHEMA = {"type": "object", "required": ["order_id", "total"],
                 "properties": {"order_id": {"type": "string"}, "total": {"type": "number"}}}
COMPARE = {"order_id": "exact", "total": "abs_tol:0.01"}


def candidates():
    return emails()


def stratum(p, catalog):
    return "all"


def solve(p, catalog):
    c = catalog.call("get_customer", email=p["email"])
    os_ = catalog.call("list_orders", customer_id=c["customer_id"])["orders"]
    d = catalog.call("filter_items", items=os_, field="status", op="==", value="delivered")
    s = catalog.call("sort_items", items=d["items"], field="total", order="desc")
    t = catalog.call("take_top", items=s["items"], k=2)
    ids = catalog.call("pluck", items=t["items"], field="order_id")
    return catalog.call("get_order", order_id=ids["values"][0]), []
