"""Native Ollama chat adapter for TypedFlow's generator and Track A."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field, replace
from http.client import HTTPException
from time import perf_counter
from typing import Any, Callable, Literal
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

from typedflow.generator.llm_protocol import LLMResult
from typedflow.llm.cache import OfflineCacheMiss, SQLiteCache, canonical_key
from typedflow.llm.profiles import OllamaProfile

Mode = Literal["json", "text"]
Transport = Callable[[str, dict[str, Any] | None], dict[str, Any]]


class OllamaError(RuntimeError):
    """The provider rejected a request or returned an unusable response."""


class ContextOverflow(OllamaError):
    """The prompt or completion could not fit without dropping context."""


class UnsupportedOption(OllamaError):
    """The requested settings cannot be honored by this provider."""


class IncompleteCompletion(OllamaError):
    """The provider did not finish the requested completion normally."""


def _provider_error(detail: str) -> OllamaError:
    lower = detail.lower()
    if any(word in lower for word in ("unsupported", "does not support", "not supported",
                                      "invalid option", "unknown option", "unknown field")):
        return UnsupportedOption(f"Ollama cannot honor the requested settings: {detail}")
    if ("context" in lower and any(word in lower for word in
                                   ("exceed", "too long", "overflow", "full", "limit", "truncate"))
            or "input length exceeds" in lower or "prompt is too long" in lower):
        return ContextOverflow(f"Ollama context overflow: {detail}")
    return OllamaError(detail)


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _http_transport(base_url: str, timeout: float) -> Transport:
    url = urlsplit(base_url)
    if (url.scheme != "http" or url.hostname not in {"127.0.0.1", "localhost", "::1"}
            or url.username is not None or url.path not in {"", "/"} or url.query or url.fragment):
        raise ValueError("Ollama requires a native loopback HTTP base_url (without /v1)")
    opener = build_opener(ProxyHandler({}), _NoRedirect())

    def send(path: str, payload: dict[str, Any] | None) -> dict[str, Any]:
        data = json.dumps(payload, ensure_ascii=False, allow_nan=False).encode() if payload is not None else None
        request = Request(base_url.rstrip("/") + path, data, {"Content-Type": "application/json"})
        try:
            with opener.open(request, timeout=timeout) as response:
                return json.load(response)
        except HTTPError as exc:
            with exc:
                detail = exc.read().decode("utf-8", errors="replace")
            raise _provider_error(f"Ollama {path} HTTP {exc.code}: {detail}") from exc

    return send


@dataclass(frozen=True)
class CallUsage:
    """One attempted chat or replay, retaining original counts and chat wall time.

    Missing provider counts are None. Replay counts describe the original chat;
    count only records with cache_hit=False when totaling new inference usage.
    """

    purpose: str
    rep: int
    mode: Mode
    model: str
    digest: str
    quantization: str
    ollama_version: str
    in_tokens: int | None
    out_tokens: int | None
    latency_ms: float
    cache_hit: bool = False
    usd: float = 0.0
    error: str | None = None


@dataclass
class OllamaResult(LLMResult):
    """Generator-compatible result; usage gives the authoritative optional counts."""

    usage: CallUsage = field(kw_only=True)


def _token_count(response: dict[str, Any], name: str) -> int | None:
    value = response.get(name)
    return value if type(value) is int and value >= 0 else None


class OllamaAdapter:
    """One synchronous adapter per profile. Inject a transport for stubbed calls.

    The transport receives a native API path and either a POST body or None for
    GET. Offline replay uses only SQLite and never invokes the transport.
    """

    def __init__(self, profile: OllamaProfile, *, cache: SQLiteCache | None = None,
                 offline: bool = False, transport: Transport | None = None, timeout: float = 120):
        if offline and cache is None:
            raise ValueError("Offline replay requires a SQLite cache")
        self.profile, self.cache, self.offline = profile, cache, offline
        self._transport = transport if transport is not None else _http_transport(profile.base_url, timeout)
        self.calls: list[CallUsage] = []

    def _request(self, path: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        try:
            response = self._transport(path, payload)
        except (OSError, HTTPException) as exc:
            raise OllamaError(f"Ollama {path} transport failed: {exc}") from exc
        except ValueError as exc:
            raise OllamaError(f"Ollama {path} returned invalid JSON") from exc
        if not isinstance(response, dict):
            raise OllamaError(f"Ollama {path} did not return a JSON object")
        if "error" in response:
            raise _provider_error(str(response["error"]))
        return response

    def _verify_identity(self) -> None:
        p = self.profile
        version = self._request("/api/version").get("version")
        if version != p.ollama_version:
            raise UnsupportedOption(f"Expected Ollama {p.ollama_version} for pinned chat settings; got {version!r}")
        models = self._request("/api/tags").get("models")
        if not isinstance(models, list):
            raise OllamaError("Ollama /api/tags did not return a models list")
        for entry in models:
            if not isinstance(entry, dict) or entry.get("name", entry.get("model")) != p.model:
                continue
            details = entry.get("details")
            quantization = details.get("quantization_level") if isinstance(details, dict) else None
            digest = entry.get("digest")
            if digest != p.digest or quantization != p.quantization:
                raise OllamaError(f"Installed {p.model} does not match pinned digest/quantization: "
                                  f"got {digest!r}/{quantization!r}, expected {p.digest}/{p.quantization}")
            return
        raise OllamaError(f"Pinned Ollama model {p.model!r} is not installed")

    def _result(self, text: str, usage: CallUsage) -> OllamaResult:
        self.calls.append(usage)
        # The existing Generator expects numeric fields. Use usage for totals
        # that must distinguish an omitted count from a real zero.
        return OllamaResult(text, usage.in_tokens or 0, usage.out_tokens or 0, usage.latency_ms, usage=usage)

    def complete(self, messages: list[dict], purpose: str, rep: int = 0, *,
                 mode: Mode | None = None, cache_scope: str = "") -> OllamaResult:
        """Complete a chat. Pass mode='text' for Track A, and a scope for isolated arms.

        Reuse the default scope and purpose for an intentionally shared first
        generation. Output validation and format repair belong to the caller.
        """
        if type(rep) is not int or rep < 0:
            raise ValueError("rep must be a nonnegative integer")
        p = self.profile
        seed = p.seed_base + rep
        if seed >= 2**63:
            raise ValueError("The effective Ollama seed must fit in a signed 64-bit integer")
        mode = ("json" if p.json_mode else "text") if mode is None else mode
        if mode not in ("json", "text"):
            raise UnsupportedOption(f"Unsupported Ollama response mode: {mode!r}")
        if not messages or any(not isinstance(m, dict) or set(m) != {"role", "content"}
                               or m["role"] not in ("system", "user", "assistant")
                               or not isinstance(m["content"], str) for m in messages):
            raise UnsupportedOption("Ollama adapter accepts only text system, user and assistant messages")
        payload = {
            "model": p.model, "messages": messages, "stream": False,
            "think": p.thinking, "truncate": False, "shift": False, "keep_alive": 0,
            "options": {"temperature": p.temperature, "num_ctx": p.num_ctx,
                        "num_predict": p.max_output_tokens, "seed": seed},
        }
        if mode == "json":
            payload["format"] = "json"
        key = canonical_key({"version": 1, "provider": p.provider, "endpoint": p.base_url.rstrip("/"),
                             "digest": p.digest, "quantization": p.quantization,
                             "ollama_version": p.ollama_version, "payload": payload, "mode": mode,
                             "purpose": purpose, "rep": rep, "scope": cache_scope})
        saved = self.cache.get(key) if self.cache is not None else None
        if saved is not None:
            return self._result(saved["text"], replace(CallUsage(**saved["usage"]), cache_hit=True))
        if self.offline:
            raise OfflineCacheMiss(f"No cached Ollama response for {p.model} {purpose} rep={rep} "
                                   f"mode={mode} scope={cache_scope!r} (key={key})")

        self._verify_identity()
        started = perf_counter()
        response: dict[str, Any] = {}
        error = None
        try:
            response = self._request("/api/chat", payload)
            reason = response.get("done_reason")
            if response.get("done") is not True or reason != "stop":
                raise IncompleteCompletion(f"Ollama completion did not stop normally (done_reason={reason!r}); "
                                           "check the context and output cap")
            if response.get("model") != p.model:
                raise OllamaError(f"Expected a completion from {p.model!r}; got {response.get('model')!r}")
            message = response.get("message")
            content = message.get("content") if isinstance(message, dict) else None
            if not isinstance(content, str) or not content.strip():
                raise OllamaError("Ollama returned no assistant text")
            if not p.thinking and message.get("thinking"):
                raise UnsupportedOption("Ollama returned thinking content despite think=false")
        except OllamaError as exc:
            error = str(exc)
            raise
        finally:
            usage = CallUsage(purpose, rep, mode, p.model, p.digest, p.quantization, p.ollama_version,
                              _token_count(response, "prompt_eval_count"), _token_count(response, "eval_count"),
                              (perf_counter() - started) * 1000, error=error)
            if error is not None:
                self.calls.append(usage)

        result = self._result(content, usage)
        if self.cache is not None:
            self.cache.put(key, {"text": content, "usage": asdict(usage)})
        return result
