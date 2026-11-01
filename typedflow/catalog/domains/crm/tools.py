"""CRM domain tools (deterministic; data from fixtures.json)."""
from __future__ import annotations

import hashlib

from typedflow.catalog import store
from typedflow.catalog.errors import ToolError
from typedflow.catalog.registry import load_fixtures, register_alternate, tool

_FX = load_fixtures("crm")
_S = {"type": "string"}
_ORDER_PROPS = {"order_id": _S, "customer_id": _S, "total": {"type": "number"},
                "status": _S, "days_since_delivery": {"type": "integer"}}
_ORDER_REQ = ["order_id", "customer_id", "total", "status", "days_since_delivery"]
_ORDER = {"type": "object", "required": _ORDER_REQ, "properties": _ORDER_PROPS}
_TICKET_PROPS = {"ticket_id": _S, "customer_id": _S, "category": _S,
                 "priority": {"type": "string", "enum": ["low", "normal", "high"]}, "status": _S}
_TICKET = {"type": "object", "required": list(_TICKET_PROPS), "properties": _TICKET_PROPS}
_RESULT = {"type": "object", "required": ["eligible", "refund_amount"],
           "properties": {"eligible": {"type": "boolean"}, "refund_amount": {"type": "number"}}}


def _in(**props):
    return {"type": "object", "required": list(props), "properties": props}


@tool("get_customer", "crm", _in(email=_S),
      {"type": "object", "required": ["customer_id", "name", "tier", "email"],
       "properties": {"customer_id": _S, "name": _S, "email": _S,
                      "tier": {"type": "string", "enum": ["basic", "gold", "platinum"]}}},
      alternates=["lookup_customer_backup"], drift=("tier", "membership_tier"))
def get_customer(email: str) -> dict:
    """Find a customer by email."""
    for c in _FX["customers"]:
        if c["email"] == email:
            return dict(c)
    raise ToolError(f"customer not found: {email}")


@tool("list_orders", "crm", _in(customer_id=_S),
      {"type": "object", "required": ["orders"],
       "properties": {"orders": {"type": "array", "items": _ORDER}}},
      alternates=["list_orders_backup"], drift=("orders", "order_list"))
def list_orders(customer_id: str) -> dict:
    """All orders of a customer."""
    return {"orders": [dict(o) for o in _FX["orders"] if o["customer_id"] == customer_id]}


@tool("get_order", "crm", _in(order_id=_S), _ORDER,
      alternates=["get_order_backup"], drift=("total", "order_total"))
def get_order(order_id: str) -> dict:
    """One order by id."""
    for o in _FX["orders"]:
        if o["order_id"] == order_id:
            return dict(o)
    raise ToolError(f"order not found: {order_id}")


@tool("get_order_summary", "crm", _in(order_id=_S), {"type": "string"})
def get_order_summary(order_id: str) -> str:
    """DECOY: human-readable order summary as a string (not structured)."""
    o = get_order(order_id)
    return f"Order {o['order_id']}: {o['status']}, total {o['total']}"


@tool("get_refund_policy", "crm", _in(tier=_S),
      {"type": "object", "required": ["tier", "window_days", "max_refund_pct"],
       "properties": {"tier": _S, "window_days": {"type": "integer"},
                      "max_refund_pct": {"type": "number"}}},
      alternates=["get_refund_policy_backup"], drift=("window_days", "window"))
def get_refund_policy(tier: str) -> dict:
    """Refund window and percentage for a tier."""
    for p in _FX["refund_policies"]:
        if p["tier"] == tier:
            return dict(p)
    raise ToolError(f"no policy for tier {tier}")


@tool("compute_refund", "crm", _in(amount={"type": "number"}, pct={"type": "number"}), _RESULT,
      drift=("refund_amount", "amount_refunded"))
def compute_refund(amount: float, pct: float) -> dict:
    """Refund amount = amount * pct / 100; marks the request eligible."""
    return {"eligible": True, "refund_amount": round(amount * pct / 100.0, 2)}


@tool("make_ineligible_result", "crm", _in(reason=_S), _RESULT)
def make_ineligible_result(reason: str) -> dict:
    """Result object for a refund that is not eligible."""
    return {"eligible": False, "refund_amount": 0.0}


def _tid(customer_id: str, category: str, priority: str) -> str:
    h = hashlib.sha1(f"{customer_id}|{category}|{priority}".encode()).hexdigest()[:6].upper()
    return f"TK-{h}"


@tool("create_ticket", "crm",
      _in(customer_id=_S, category=_S,
          priority={"type": "string", "enum": ["low", "normal", "high"]}),
      _TICKET, side_effect=True)
def create_ticket(customer_id: str, category: str, priority: str) -> dict:
    """Open a support ticket (idempotent: same args return the same ticket)."""
    tid = _tid(customer_id, category, priority)
    return dict(store.STORE["tickets"].setdefault(tid, {
        "ticket_id": tid, "customer_id": customer_id, "category": category,
        "priority": priority, "status": "open"}))


@tool("list_tickets", "crm", _in(customer_id=_S),
      {"type": "object", "required": ["tickets"],
       "properties": {"tickets": {"type": "array", "items": _TICKET}}})
def list_tickets(customer_id: str) -> dict:
    """Tickets of a customer sorted by ticket id."""
    ts = [dict(t) for t in store.STORE["tickets"].values() if t["customer_id"] == customer_id]
    return {"tickets": sorted(ts, key=lambda t: t["ticket_id"])}


@tool("escalate_ticket", "crm", _in(ticket_id=_S), _TICKET, side_effect=True)
def escalate_ticket(ticket_id: str) -> dict:
    """Escalate a ticket to high priority (idempotent)."""
    t = store.STORE["tickets"].get(ticket_id)
    if t is None:
        raise ToolError(f"ticket not found: {ticket_id}")
    t["status"], t["priority"] = "escalated", "high"
    return dict(t)


register_alternate("get_customer", "lookup_customer_backup")
register_alternate("list_orders", "list_orders_backup")
register_alternate("get_order", "get_order_backup")
register_alternate("get_refund_policy", "get_refund_policy_backup")
