"""Two few-shot examples from the toy_weather domain (never an evaluated domain)."""
from __future__ import annotations

R = lambda p: {"ref": p}  # noqa: E731
C = lambda v: {"const": v}  # noqa: E731

ADVICE_TASK = {
    "objective": "Should a person in the given city take an umbrella today?",
    "inputs": {"city": "Lahore"},
    "allowed_tools": ["get_city_coords", "get_forecast", "make_advice"],
    "output_schema": {"type": "object", "required": ["advice"],
                      "properties": {"advice": {"type": "string"}}},
}
ADVICE_TFSM = {
    "spec_version": "tfsm/1", "name": "umbrella_advice", "inputs": {"city": {"type": "string"}},
    "initial": "start",
    "states": [{"name": "start", "description": "Nothing known"},
               {"name": "ready", "description": "Input accepted"},
               {"name": "have_coords", "description": "Coordinates loaded"},
               {"name": "have_forecast", "description": "Forecast loaded"},
               {"name": "done", "terminal": "success"}],
    "transitions": [
        {"id": "t0", "trigger": "begin", "source": "start", "dest": "ready",
         "description": "No tool needed here, so there is no action key"},
        {"id": "t1", "trigger": "locate", "source": "ready", "dest": "have_coords",
         "action": {"tool": "get_city_coords", "args": {"city": R("input.city")}, "output_key": "coords"}},
        {"id": "t2", "trigger": "forecast", "source": "have_coords", "dest": "have_forecast",
         "action": {"tool": "get_forecast", "args": {"lat": R("coords.lat"), "lon": R("coords.lon")},
                    "output_key": "forecast"}},
        {"id": "t3", "trigger": "umbrella", "source": "have_forecast", "dest": "done",
         "guard": {"ref": "forecast.rain_mm", "op": ">", "value": C(1)},
         "action": {"tool": "make_advice", "args": {"advice": C("take an umbrella")}, "output_key": "result"}},
        {"id": "t4", "trigger": "no_umbrella", "source": "have_forecast", "dest": "done",
         "action": {"tool": "make_advice", "args": {"advice": C("no umbrella needed")}, "output_key": "result"}},
    ],
    "output": R("result"), "limits": {"max_visits_per_state": 3, "max_steps": 30},
}
ADVICE_DAG = {
    "spec_version": "tfdag/1", "inputs": {"city": {"type": "string"}},
    "nodes": [
        {"id": "n1", "tool": "get_city_coords", "args": {"city": R("input.city")}, "deps": []},
        {"id": "n2", "tool": "get_forecast", "args": {"lat": R("n1.lat"), "lon": R("n1.lon")}, "deps": ["n1"]},
        {"id": "n3", "tool": "make_advice", "args": {"advice": C("check the forecast summary")}, "deps": ["n2"]}],
    "output": R("n3"),
}
STOCK_TASK = {
    "objective": "Report the current stock price of ACME Corp.",
    "inputs": {},
    "allowed_tools": ["get_city_coords", "get_forecast", "make_advice"],
    "output_schema": {"type": "object", "required": ["price"], "properties": {"price": {"type": "number"}}},
}
ABSTAIN_TFSM = {
    "spec_version": "tfsm/1", "name": "abstain", "inputs": {}, "initial": "start",
    "states": [{"name": "start"}, {"name": "abstain", "terminal": "abstained"}],
    "transitions": [{"id": "t1", "trigger": "give_up", "source": "start", "dest": "abstain",
                     "description": "No tool can fetch stock prices"}],
    "output": R("result"),
}
ABSTAIN_DAG = {"spec_version": "tfdag/1", "inputs": {}, "nodes": [], "output": R("none")}

EXAMPLES = {"tfsm": [(ADVICE_TASK, ADVICE_TFSM), (STOCK_TASK, ABSTAIN_TFSM)],
            "tfdag": [(ADVICE_TASK, ADVICE_DAG), (STOCK_TASK, ABSTAIN_DAG)]}
