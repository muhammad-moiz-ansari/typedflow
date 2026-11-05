"""Read the shared JSON-compatible Ollama model profiles."""

import json
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class OllamaProfile(BaseModel):
    """Pinned identity and supported native chat settings for one local model."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    provider: Literal["ollama"] = "ollama"
    base_url: str
    model: str = Field(min_length=1)
    digest: str = Field(pattern=r"^[a-f0-9]{64}$")
    quantization: str = Field(min_length=1)
    ollama_version: str = Field(min_length=1)
    temperature: float = Field(ge=0, allow_inf_nan=False)
    max_output_tokens: int = Field(gt=0)
    num_ctx: int = Field(gt=0)
    thinking: bool
    json_mode: bool
    seed_base: int = Field(ge=0)
    input_usd_per_million: Literal[0] = 0
    output_usd_per_million: Literal[0] = 0
    # Shared profile metadata, not used as native chat request parameters.
    openai_base_url: str | None = None
    recorded_on: str | None = None


def load_profile(path: str | Path, name: str) -> OllamaProfile:
    """Load one named profile without adding a YAML dependency or fallback settings."""
    config = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    if not isinstance(config, dict) or config.get("config_version") != 1:
        raise ValueError("Expected version 1 of the shared model configuration")
    if config.get("allow_paid_api") is not False or config.get("concurrency") != 1:
        raise ValueError("Ollama experiment profiles must be local-only with concurrency 1")
    models = config.get("models")
    if not isinstance(models, dict) or name not in models:
        raise ValueError(f"Unknown Ollama profile: {name!r}")
    return OllamaProfile.model_validate(models[name])
