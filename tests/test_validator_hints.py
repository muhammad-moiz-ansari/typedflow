"""Specific regeneration hints for the most common generation mistakes (wording only)."""
from typedflow.validator.hints import output_hint, schema_hint

COUNT = {"type": "object", "required": ["count"], "properties": {"count": {"type": "integer"}}}


def test_guard_hint_explains_const_wrapping():
    assert '{"const"' in schema_hint("/transitions/2/guard", "tfsm/1")


def test_args_and_action_hints():
    assert "const" in schema_hint("/nodes/0/args/email", "tfdag/1")
    assert "output_key" in schema_hint("/transitions/0/action", "tfsm/1")


def test_other_schema_error_keeps_generic_hint():
    assert schema_hint("/limits", "tfsm/1") == "Fix the field so it matches the tfsm/1 schema."


def test_output_hint_names_shape_and_whole_result():
    hint = output_hint(COUNT, "n3")
    assert "object" in hint and "count" in hint and '"n3"' in hint and "WHOLE" in hint
    assert output_hint(None, "n3") == "Produce an output matching task.output_schema."


def test_validators_emit_the_specific_hints():
    from typedflow.validator import tfdag
    from typedflow.catalog import load_domains
    spec = {"spec_version": "tfdag/1", "inputs": {"email": {"type": "string"}},
            "nodes": [{"id": "n1", "tool": "get_customer", "args": {"email": {"ref": "input.email"}}, "deps": []}],
            "output": {"ref": "n1.customer_id"}}
    task = {"allowed_tools": ["get_customer"], "inputs": {"email": "a@b.c"}, "output_schema": COUNT}
    report = tfdag.validate(spec, task, catalog=load_domains(("common", "crm")))
    hints = [i.hint for i in report.errors if i.code == "V060"]
    assert hints and all("WHOLE" in h for h in hints)


def test_null_action_hint_says_delete_the_key():
    assert "delete the" in schema_hint("/transitions/3/action", "tfsm/1")
    assert "output_key" in schema_hint("/transitions/0/action/output_key", "tfsm/1")


def test_output_hint_names_the_step_that_already_matches():
    producers = {"n2": [{"type": "object", "required": ["orders"], "properties": {"orders": {"type": "array"}}}],
                 "n3": [COUNT]}
    hint = output_hint(COUNT, "n3", producers)
    assert '{"ref": "n3"}' in hint and '"n2"' not in hint


def test_tfsm_output_hint_suggests_the_matching_output_key():
    from typedflow.validator import tfsm
    from typedflow.catalog import load_domains
    spec = {"spec_version": "tfsm/1", "name": "x", "inputs": {"email": {"type": "string"}}, "initial": "a",
            "states": [{"name": "a"}, {"name": "b"}, {"name": "done", "terminal": "success"}],
            "transitions": [
                {"id": "t1", "trigger": "g", "source": "a", "dest": "b",
                 "action": {"tool": "get_customer", "args": {"email": {"ref": "input.email"}}, "output_key": "c"}},
                {"id": "t2", "trigger": "o", "source": "b", "dest": "done",
                 "action": {"tool": "list_orders", "args": {"customer_id": {"ref": "c.customer_id"}}, "output_key": "orders"}},
            ], "output": {"ref": "orders.orders"}, "limits": {"max_visits_per_state": 2, "max_steps": 10}}
    task = {"allowed_tools": ["get_customer", "list_orders"], "inputs": {"email": "a@b.c"},
            "output_schema": {"type": "object", "required": ["orders"], "properties": {"orders": {"type": "array"}}}}
    report = tfsm.validate(spec, task, catalog=load_domains(("common", "crm")))
    hints = [i.hint for i in report.errors if i.code == "V060"]
    assert hints and '{"ref": "orders"}' in hints[0]
