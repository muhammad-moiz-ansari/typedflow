"""toy_weather: few-shot examples ONLY, never evaluated."""
from __future__ import annotations

from typedflow.catalog.errors import ToolError
from typedflow.catalog.registry import load_fixtures, tool

_FX = load_fixtures("toy_weather")["cities"]
_S = {"type": "string"}
_N = {"type": "number"}


@tool("get_city_coords", "toy_weather",
      {"type": "object", "required": ["city"], "properties": {"city": _S}},
      {"type": "object", "required": ["lat", "lon"], "properties": {"lat": _N, "lon": _N}})
def get_city_coords(city: str) -> dict:
    """Latitude/longitude of a city."""
    for c in _FX:
        if c["city"] == city:
            return {"lat": c["lat"], "lon": c["lon"]}
    raise ToolError("unknown city")


@tool("get_forecast", "toy_weather",
      {"type": "object", "required": ["lat", "lon"], "properties": {"lat": _N, "lon": _N}},
      {"type": "object", "required": ["temp_c", "rain_mm", "summary"],
       "properties": {"temp_c": _N, "rain_mm": _N, "summary": _S}})
def get_forecast(lat: float, lon: float) -> dict:
    """Today's forecast at a coordinate."""
    for c in _FX:
        if c["lat"] == lat and c["lon"] == lon:
            return {"temp_c": c["temp_c"], "rain_mm": c["rain_mm"], "summary": c["summary"]}
    raise ToolError("no forecast")


@tool("make_advice", "toy_weather",
      {"type": "object", "required": ["advice"], "properties": {"advice": _S}},
      {"type": "object", "required": ["advice"], "properties": {"advice": _S}})
def make_advice(advice: str) -> dict:
    """Wrap an advice sentence."""
    return {"advice": advice}
