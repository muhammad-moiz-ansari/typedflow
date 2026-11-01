"""medium: total of delivered orders (4 calls)."""
from typedflow.tasks.templates.crm_common import emails

NAME, DOMAIN, DIFFICULTY, REQUIRES_BRANCH = "delivered_total", "crm", "medium", False
OBJECTIVE = "What is the total value of all delivered orders of the customer with email {email}?"
ALLOWED = ["get_customer", "list_orders", "filter_items", "sum_field", "count_items",
           "get_order_summary"]
DROP_FOR_INFEASIBLE = "sum_field"
OUTPUT_SCHEMA = {"type": "object", "required": ["total"],
                 "properties": {"total": {"type": "number"}}}
COMPARE = {"total": "abs_tol:0.01"}


def candidates():
    return emails()


def stratum(p, catalog):
    return "all"


def solve(p, catalog):
    c = catalog.call("get_customer", email=p["email"])
    os_ = catalog.call("list_orders", customer_id=c["customer_id"])["orders"]
    d = catalog.call("filter_items", items=os_, field="status", op="==", value="delivered")
    return catalog.call("sum_field", items=d["items"], field="total"), []
