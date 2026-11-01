import pytest

from typedflow.catalog import load_domains, store
from typedflow.catalog.errors import ToolError

C = load_domains()


@pytest.fixture(autouse=True)
def _reset():
    store.reset()


def test_customer_and_orders():
    c = C.call("get_customer", email="ana@example.com")
    assert c["tier"] == "gold"
    orders = C.call("list_orders", customer_id=c["customer_id"])["orders"]
    assert orders and all(o["customer_id"] == c["customer_id"] for o in orders)
    assert C.call("get_order", order_id=orders[0]["order_id"]) == orders[0]
    assert isinstance(C.call("get_order_summary", order_id=orders[0]["order_id"]), str)


def test_not_found():
    with pytest.raises(ToolError):
        C.call("get_customer", email="x@y.z")


def test_refund_tools():
    assert C.call("compute_refund", amount=100.0, pct=80.0) == {"eligible": True, "refund_amount": 80.0}
    assert C.call("make_ineligible_result", reason="r")["eligible"] is False
    assert C.call("get_refund_policy", tier="gold")["window_days"] == 30


def test_tickets_idempotent_and_reset():
    a = C.call("create_ticket", customer_id="C-1001", category="d", priority="normal")
    b = C.call("create_ticket", customer_id="C-1001", category="d", priority="normal")
    assert a == b and len(C.call("list_tickets", customer_id="C-1001")["tickets"]) == 1
    assert C.call("escalate_ticket", ticket_id=a["ticket_id"])["priority"] == "high"
    store.reset()
    assert C.call("list_tickets", customer_id="C-1001")["tickets"] == []


def test_alternates_same_contract():
    for p in ("get_customer", "list_orders", "get_order", "get_refund_policy"):
        alt = C.get(p).alternates[0]
        assert C.describe(alt)["input_schema"] == C.describe(p)["input_schema"]
        assert C.describe(alt)["output_schema"] == C.describe(p)["output_schema"]


def test_drift_schema():
    s2 = C.describe("get_order", 2)["output_schema"]
    assert "order_total" in s2["properties"] and "total" not in s2["required"]


def test_common_tools():
    items = [{"a": 3, "s": "x"}, {"a": 1, "s": "y"}, {"a": 2, "s": "x"}]
    assert C.call("filter_items", items=items, field="s", op="==", value="x")["items"] == [items[0], items[2]]
    assert [i["a"] for i in C.call("sort_items", items=items, field="a", order="desc")["items"]] == [3, 2, 1]
    assert len(C.call("take_top", items=items, k=2)["items"]) == 2
    assert C.call("count_items", items=items) == {"count": 3}
    assert C.call("sum_field", items=items, field="a") == {"total": 6}
    assert C.call("pluck", items=items, field="s") == {"values": ["x", "y", "x"]}
