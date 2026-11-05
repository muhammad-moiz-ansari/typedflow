"""Offline fault schedule, persistence and monitoring tests, without Sherpa."""

from copy import deepcopy
from dataclasses import replace
import hashlib
import json

import pytest

from typedflow.catalog import load_domains, store
from typedflow.catalog.errors import ToolError, ToolTimeout, ToolUnavailable
from typedflow.catalog.registry import Catalog, ToolSpec
from typedflow.runtime.errors import RuntimeFailure
from typedflow.runtime.faults import CLASSES, FaultConfig, FaultInjector, schedule_hash, scheduled_fault
from typedflow.runtime.monitor import ExecutionMonitor

OUTPUT = {"type": "object", "properties": {"value": {"type": "integer"}}, "required": ["value"]}


@pytest.fixture
def catalog():
    def fn(**kwargs):
        return {"value": 7}
    tool = ToolSpec("primary", "synthetic", {"type": "object", "additionalProperties": False},
                    deepcopy(OUTPUT), fn, alternates=("backup",), drift=("value", "new_value"))
    return Catalog({"primary": tool, "backup": replace(tool, name="backup", alternates=())})


def script(monkeypatch, fault, tool=None):
    monkeypatch.setattr("typedflow.runtime.faults.scheduled_fault",
                        lambda config, name, k: fault if k == 1 and (tool is None or tool == name) else None)


def invoke(monitor, name="primary", **kwargs):
    return monitor.invoke(name, kwargs, transition_id="t1", state="start",
                          allowed_tools=set(monitor.catalog.registry),
                          declared_contract=deepcopy(monitor.catalog.describe(name)))


def test_schedule_matches_independent_sha256_reference():
    config = FaultConfig(task_id="task-α", rate=0.25, rep=2)
    assert f'{schedule_hash("fault", config, "get_customer", 1):064x}' == "0fe298129fc06f03798b0c1b6bf07fcfc9499a240fc369b0422adb2d5cc2f2ba"
    assert f'{schedule_hash("class", config, "get_customer", 1):064x}' == "3857ce7ffff6d09617e5d0745566013bbbdf5a30d860c13bf71770e1f3cd32e2"
    for tool in ("get_customer", "get_order", "list_orders"):
        for k in range(1, 100):
            def digest(namespace):
                value = json.dumps([namespace, 4015, "task-α", 2, tool, k], ensure_ascii=False,
                                   separators=(",", ":")).encode("utf-8")
                return int(hashlib.sha256(value).hexdigest(), 16)
            assert schedule_hash("fault", config, tool, k) == digest("fault")
            expected = CLASSES[digest("class") % 5] if digest("fault") * 4 < 2**256 else None
            assert scheduled_fault(config, tool, k) == expected
            assert scheduled_fault(replace(config, rate=0), tool, k) is None
            assert scheduled_fault(replace(config, rate=1), tool, k) in CLASSES
    assert schedule_hash("fault", config, "get_customer", 1) != schedule_hash("class", config, "get_customer", 1)
    assert schedule_hash("fault", config, "get_customer", 1) != schedule_hash("fault", replace(config, rep=3), "get_customer", 1)


@pytest.mark.parametrize("kwargs", [{"rate": -0.1}, {"rate": 1.1}, {"rate": float("nan")},
                                     {"rate": True}, {"rep": -1}, {"rep": True}, {"rate": 0.25}])
def test_invalid_fault_config(kwargs):
    with pytest.raises(ValueError):
        FaultConfig(**kwargs)


@pytest.mark.parametrize("fault", CLASSES)
def test_fault_effects_and_persistence(catalog, monkeypatch, fault):
    script(monkeypatch, fault)
    executed = []
    original = catalog.get("primary")
    catalog.registry["primary"] = replace(original, fn=lambda **kwargs: executed.append(kwargs) or {"value": 7})
    injector = FaultInjector(catalog, FaultConfig(task_id="test", rate=1))
    for k in range(1, 4):
        active = k == 1 or fault in ("schema_drift", "unavailable", "persistent_error")
        if active and fault in ("timeout", "unavailable", "persistent_error"):
            error = {"timeout": ToolTimeout, "unavailable": ToolUnavailable, "persistent_error": ToolError}[fault]
            with pytest.raises(error):
                injector.call("primary", {})
        else:
            output = injector.call("primary", {})
            if active and fault == "malformed_output":
                assert output != {"value": 7}
            else:
                assert output == ({"new_value": 7} if active and fault == "schema_drift" else {"value": 7})
    assert injector.counts == {"primary": 3}
    assert len(injector.events) == (1 if fault in ("timeout", "malformed_output") else 3)
    assert all(event.trigger_k == 1 and event.fault_class == fault for event in injector.events)
    assert len(executed) == {"timeout": 2, "malformed_output": 3, "schema_drift": 3,
                             "unavailable": 0, "persistent_error": 0}[fault]
    assert injector.recoverable is True
    assert injector.live_revision("primary") == (2 if fault == "schema_drift" else 1)
    assert catalog.describe("primary")["output_schema"] == OUTPUT


def test_persistent_class_precedence_is_explicit(catalog, monkeypatch):
    monkeypatch.setattr("typedflow.runtime.faults.scheduled_fault",
                        lambda config, tool, k: "schema_drift" if k == 1 else "timeout")
    injector = FaultInjector(catalog, FaultConfig(task_id="test", rate=1))
    assert injector.call("primary", {}) == injector.call("primary", {}) == {"new_value": 7}
    assert [event.fault_class for event in injector.events] == ["schema_drift", "schema_drift"]


@pytest.mark.parametrize("fault", ["unavailable", "persistent_error"])
def test_blocking_fault_recoverability_requires_registered_alternate(catalog, monkeypatch, fault):
    script(monkeypatch, fault)
    del catalog.registry["backup"]
    injector = FaultInjector(catalog, FaultConfig(task_id="test", rate=1))
    with pytest.raises(ToolError):
        injector.call("primary", {})
    assert injector.recoverable is False and not injector.events[0].recoverable


def test_independent_runs_and_interleaved_tools_are_reproducible(catalog):
    def run(order):
        injector = FaultInjector(catalog, FaultConfig(task_id="paired", rate=0.5, rep=2))
        outcomes = {}
        for tool in order:
            k = injector.counts[tool] + 1
            try:
                outcomes[tool, k] = injector.call(tool, {})
            except ToolError as exc:
                outcomes[tool, k] = type(exc).__name__
        return injector, outcomes
    first, one = run(["primary", "backup"] * 8)
    second, two = run(["primary"] * 8 + ["backup"] * 8)
    assert one == two
    key = lambda event: (event.tool, event.k)
    assert sorted(first.events, key=key) == sorted(second.events, key=key)
    assert first.active == second.active and first.counts == second.counts
    assert first.events is not second.events and first.active is not second.active


@pytest.mark.parametrize(("fault", "kind"), [("timeout", "tool_timeout"), ("unavailable", "tool_unavailable"),
                                              ("persistent_error", "tool_error"),
                                              ("malformed_output", "output_schema_violation"),
                                              ("schema_drift", "schema_drift")])
def test_monitor_classification_and_failure_snapshots(catalog, monkeypatch, fault, kind):
    script(monkeypatch, fault)
    monitor = ExecutionMonitor(catalog, FaultConfig(task_id="test", rate=1))
    with pytest.raises(RuntimeFailure) as caught:
        invoke(monitor)
    record, = monitor.failures
    assert caught.value.failure_record is record
    assert record.failure_class == kind and record.transition_id == "t1" and record.state == "start"
    assert record.declared_schema == OUTPUT
    assert record.output_observed == (fault in ("malformed_output", "schema_drift"))
    if fault == "schema_drift":
        assert record.observed_output == {"new_value": 7}
        assert record.live_schema["required"] == ["new_value"]
    else:
        assert record.live_schema == OUTPUT
    assert monitor.calls[0]["fault_injected"] and monitor.calls[0]["k"] == 1
    assert record.to_dict()["class"] == kind
    json.dumps(record.to_dict())


def test_preflight_failures_do_not_advance_schedule(catalog):
    monitor = ExecutionMonitor(catalog)
    with pytest.raises(RuntimeFailure, match="not allowed"):
        monitor.invoke("primary", {}, state="s", transition_id="t", allowed_tools=set(), declared_contract=None)
    with pytest.raises(RuntimeFailure) as caught:
        invoke(monitor, extra=1)
    assert caught.value.kind == "input_schema_violation"
    assert monitor.injector.counts == {} and monitor.calls == []


def test_unsupported_drift_is_explicit_and_never_resampled(catalog, monkeypatch):
    script(monkeypatch, "schema_drift")
    catalog.registry["primary"] = replace(catalog.get("primary"), drift=None,
                                          fn=lambda **kwargs: pytest.fail("Unsupported target called its tool"))
    monitor = ExecutionMonitor(catalog, FaultConfig(task_id="test", rate=1))
    with pytest.raises(RuntimeFailure) as caught:
        invoke(monitor)
    assert caught.value.kind == "unsupported_fault_target"
    assert not monitor.injector.events and not monitor.injector.active
    assert monitor.injector.recoverable is None
    assert monitor.injector.rejected[0]["class"] == "schema_drift"
    assert not monitor.calls[0]["fault_injected"]


def test_write_then_malformed_and_explicit_retry_are_idempotent(monkeypatch):
    catalog = load_domains()
    store.reset()
    script(monkeypatch, "malformed_output", tool="create_ticket")
    monitor = ExecutionMonitor(catalog, FaultConfig(task_id="write", rate=1))
    args = dict(customer_id="C-1007", category="delivery", priority="normal")
    with pytest.raises(RuntimeFailure) as caught:
        invoke(monitor, "create_ticket", **args)
    record = caught.value.failure_record
    assert record.side_effect and record.store_changed and record.output_observed
    assert len(store.STORE["tickets"]) == 1
    first_snapshot = deepcopy(store.STORE)
    result = invoke(monitor, "create_ticket", **args)
    assert result["ticket_id"] in store.STORE["tickets"]
    assert store.STORE == first_snapshot and len(monitor.failures) == 1
    assert record.store_after == first_snapshot and record.store_before["tickets"] == {}
    assert [call["k"] for call in monitor.calls] == [1, 2]
    assert not monitor.calls[1]["fault_injected"]


def test_unconstrained_schema_cannot_silently_fake_malformed_output(catalog, monkeypatch):
    script(monkeypatch, "malformed_output")
    catalog.registry["primary"] = replace(catalog.get("primary"), output_schema={})
    monitor = ExecutionMonitor(catalog, FaultConfig(task_id="test", rate=1))
    with pytest.raises(RuntimeFailure) as caught:
        invoke(monitor)
    assert caught.value.kind == "unsupported_fault_target"
    assert monitor.injector.events == [] and monitor.injector.rejected


def test_zero_rate_has_no_faults_and_preserves_real_calls(catalog):
    monitor = ExecutionMonitor(catalog)
    assert invoke(monitor) == invoke(monitor) == {"value": 7}
    assert monitor.injector.counts == {"primary": 2}
    assert not monitor.injector.events and not monitor.failures and monitor.injector.recoverable is None


@pytest.mark.parametrize(("output", "kind"), [({"new_value": 7}, "schema_drift"),
                                              ({"wrong": 7}, "output_schema_violation"),
                                              (None, "output_schema_violation")])
def test_declared_and_live_validation_distinguish_natural_drift(catalog, output, kind):
    catalog.registry["primary"] = replace(catalog.get("primary"), revision=2, fn=lambda **kwargs: output)
    monitor = ExecutionMonitor(catalog)
    with pytest.raises(RuntimeFailure) as caught:
        invoke(monitor)
    assert caught.value.kind == kind
    record = caught.value.failure_record
    assert record.output_observed and record.observed_output == output
    assert not monitor.calls[0]["fault_injected"]
    assert record.live_schema["required"] == ["new_value"]


def test_external_budget_failure_can_be_handed_off_once(catalog):
    monitor = ExecutionMonitor(catalog)
    exc = RuntimeFailure("budget_exhausted", "No recovery calls remain")
    first = monitor.record_failure(exc, transition_id="t1", state="start")
    assert monitor.record_failure(exc, transition_id="t1", state="start") is first
    assert len(monitor.failures) == 1 and first.to_dict()["class"] == "budget_exhausted"
