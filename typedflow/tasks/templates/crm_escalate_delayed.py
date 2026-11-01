"""hard + branch + side effects: ticket for delayed orders, escalate non-basic tiers."""
from typedflow.tasks.templates.crm_common import FX, emails

NAME, DOMAIN, DIFFICULTY, REQUIRES_BRANCH = "escalate_delayed", "crm", "hard", True
OBJECTIVE = ("Customer {email} has delayed orders. Open a ticket in category 'delivery' with "
             "priority 'normal'; if the customer is not on the basic tier, escalate it. "
             "Return the customer's tickets.")
ALLOWED = ["get_customer", "list_orders", "filter_items", "count_items", "create_ticket",
           "escalate_ticket", "list_tickets", "get_order_summary"]
DROP_FOR_INFEASIBLE = None
OUTPUT_SCHEMA = {"type": "object", "required": ["tickets"],
                 "properties": {"tickets": {"type": "array"}}}
COMPARE = {"tickets": "ordered"}


def candidates():
    return emails()


def stratum(p, catalog):
    return catalog.call("get_customer", email=p["email"])["tier"]


def solve(p, catalog):
    c = catalog.call("get_customer", email=p["email"])
    os_ = catalog.call("list_orders", customer_id=c["customer_id"])["orders"]
    d = catalog.call("filter_items", items=os_, field="status", op="==", value="delayed")
    assert catalog.call("count_items", items=d["items"])["count"] > 0
    t = catalog.call("create_ticket", customer_id=c["customer_id"], category="delivery",
                     priority="normal")
    if c["tier"] != "basic":
        catalog.call("escalate_ticket", ticket_id=t["ticket_id"])
    res = catalog.call("list_tickets", customer_id=c["customer_id"])
    return res, res["tickets"]
