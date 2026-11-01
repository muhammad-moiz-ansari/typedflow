"""easy: count a customer's orders (3 calls)."""
from typedflow.tasks.templates.crm_common import emails

NAME, DOMAIN, DIFFICULTY, REQUIRES_BRANCH = "order_count", "crm", "easy", False
OBJECTIVE = "How many orders has the customer with email {email} placed?"
ALLOWED = ["get_customer", "list_orders", "count_items", "get_order_summary", "filter_items"]
DROP_FOR_INFEASIBLE = None
OUTPUT_SCHEMA = {"type": "object", "required": ["count"],
                 "properties": {"count": {"type": "integer"}}}
COMPARE = {"count": "exact"}


def candidates():
    return emails()


def stratum(p, catalog):
    return "all"


def solve(p, catalog):
    c = catalog.call("get_customer", email=p["email"])
    n = len(catalog.call("list_orders", customer_id=c["customer_id"])["orders"])
    return {"count": n}, []
