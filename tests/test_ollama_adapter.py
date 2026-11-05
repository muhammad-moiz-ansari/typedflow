import json
from copy import deepcopy
from pathlib import Path

import pytest
from pydantic import ValidationError

from typedflow.generator.generator import Generator
from typedflow.generator.llm_protocol import LLMResult
from typedflow.llm.cache import OfflineCacheMiss, SQLiteCache
from typedflow.llm.ollama import (
    ContextOverflow,
    IncompleteCompletion,
    OllamaAdapter,
    OllamaError,
    UnsupportedOption,
)
from typedflow.llm.profiles import OllamaProfile, load_profile

MESSAGES = [{"role": "system", "content": "Return a short answer."},
            {"role": "user", "content": "Test prompt."}]


@pytest.fixture(params=[
    ("qwen3.5:4b", 8192, "d8b0f5e9760cd1682034f292d7ef72ec46f432149be0df7574bf2d6e92e38c04"),
    ("qwen3:8b", 4096, "500a1f067a9f782620b40bee6f7b0c89e17ae61f686b92c24933e4ca4b2b8b41"),
])
def profile(request):
    model, num_ctx, digest = request.param
    return OllamaProfile(base_url="http://127.0.0.1:11434", model=model, num_ctx=num_ctx,
                         digest=digest, quantization="Q4_K_M", ollama_version="0.40.4",
                         thinking=False, json_mode=True, temperature=0, max_output_tokens=1500, seed_base=4015)


class FakeOllama:
    def __init__(self, profile, *outputs):
        self.profile, self.outputs = profile, list(outputs)
        self.requests = []
        self.installed = [{"name": profile.model, "digest": profile.digest,
                           "details": {"quantization_level": profile.quantization}}]
        self.version = profile.ollama_version

    def __call__(self, path, payload):
        self.requests.append((path, deepcopy(payload)))
        if path == "/api/version":
            return {"version": self.version}
        if path == "/api/tags":
            return {"models": self.installed}
        assert path == "/api/chat"
        reply = self.outputs.pop(0) if self.outputs else '{"ok": true}'
        if isinstance(reply, Exception):
            raise reply
        if isinstance(reply, dict):
            return reply
        return {"model": self.profile.model, "done": True, "done_reason": "stop",
                "message": {"role": "assistant", "content": reply},
                "prompt_eval_count": 24, "eval_count": 6}


def no_transport(*args):
    pytest.fail(f"Offline replay invoked a transport: {args[0]}")


def test_profile_loader_uses_shared_format_and_rejects_unknown_settings(profile, tmp_path):
    path = tmp_path / "models.yaml"
    settings = profile.model_dump()
    config = {"config_version": 1, "allow_paid_api": False, "concurrency": 1,
              "models": {"primary": settings}}
    path.write_text(json.dumps(config), encoding="utf-8-sig")
    assert load_profile(path, "primary") == profile
    settings["top_k"] = 20
    path.write_text(json.dumps(config), encoding="utf-8")
    with pytest.raises(ValidationError, match="top_k"):
        load_profile(path, "primary")


def test_request_settings_and_call_usage(profile, monkeypatch):
    fake = FakeOllama(profile, '{"ok": true}', "Node 1: Start", "{}", "{}")
    adapter = OllamaAdapter(profile, transport=fake)
    times = iter([1.0, 1.125] * 4)
    monkeypatch.setattr("typedflow.llm.ollama.perf_counter", lambda: next(times))
    result = adapter.complete(MESSAGES, "generate", 2)
    assert isinstance(result, LLMResult)
    assert (result.in_tokens, result.out_tokens, result.latency_ms) == (24, 6, 125)
    assert (result.usage.model, result.usage.digest, result.usage.purpose, result.usage.rep) == (
        profile.model, profile.digest, "generate", 2)
    assert result.usage.usd == 0 and not result.usage.cache_hit
    assert fake.requests == [
        ("/api/version", None), ("/api/tags", None),
        ("/api/chat", {"model": profile.model, "messages": MESSAGES, "stream": False, "format": "json",
                       "think": False, "truncate": False, "shift": False, "keep_alive": 0,
                       "options": {"temperature": 0, "num_ctx": profile.num_ctx,
                                   "num_predict": 1500, "seed": 4017}}),
    ]
    assert adapter.complete(MESSAGES, "track_a", mode="text").text == "Node 1: Start"
    assert "format" not in fake.requests[-1][1]
    for purpose in ("repair", "replan"):
        assert adapter.complete(MESSAGES, purpose).usage.purpose == purpose
        assert fake.requests[-1][1]["format"] == "json"


def test_cache_replays_canonically_and_isolates_requests(profile, tmp_path):
    path = tmp_path / "calls.sqlite"
    fake = FakeOllama(profile)
    writer = OllamaAdapter(profile, cache=SQLiteCache(path), transport=fake)
    original = writer.complete(MESSAGES, "generate")
    assert writer.complete(MESSAGES, "generate").usage.cache_hit
    assert len(fake.requests) == 3

    def offline(p=profile):
        return OllamaAdapter(p, cache=SQLiteCache(path), offline=True, transport=no_transport)

    replay = offline().complete([dict(reversed(list(m.items()))) for m in MESSAGES], "generate")
    assert replay.text == original.text
    assert replay.usage.cache_hit and replay.usage.error is None
    assert replay.usage.latency_ms == original.usage.latency_ms
    assert (replay.usage.in_tokens, replay.usage.out_tokens) == (24, 6)
    assert replay.usage.digest == profile.digest and replay.usage.ollama_version == profile.ollama_version
    for messages, purpose, opts in [
        (MESSAGES[::-1], "generate", {}),
        (MESSAGES, "format_repair", {}),
        (MESSAGES, "generate", {"rep": 1}),
        (MESSAGES, "generate", {"mode": "text"}),
        (MESSAGES, "generate", {"cache_scope": "G1-U2"}),
        (MESSAGES, "generate", {"cache_scope": "G1-V2"}),
    ]:
        with pytest.raises(OfflineCacheMiss):
            offline().complete(messages, purpose, **opts)
        assert not writer.complete(messages, purpose, **opts).usage.cache_hit
        assert offline().complete(messages, purpose, **opts).usage.cache_hit
    for setting in [dict(digest="a" * 64), dict(model="new-tag"), dict(ollama_version="0.0.0"),
                    dict(thinking=True), dict(num_ctx=16384), dict(max_output_tokens=123),
                    dict(seed_base=4090), dict(temperature=0.1)]:
        with pytest.raises(OfflineCacheMiss, match="No cached Ollama response"):
            offline(profile.model_copy(update=setting)).complete(MESSAGES, "generate")


def test_missing_usage_is_explicit_even_on_replay(profile, tmp_path):
    cache = SQLiteCache(tmp_path / "calls.sqlite")
    response = {"model": profile.model, "done": True, "done_reason": "stop",
                "message": {"content": "{}"}, "prompt_eval_count": 0}
    OllamaAdapter(profile, cache=cache, transport=FakeOllama(profile, response)).complete(MESSAGES, "generate")
    replay = OllamaAdapter(profile, cache=cache, offline=True, transport=no_transport)
    result = replay.complete(MESSAGES, "generate")
    assert result.usage.cache_hit and result.usage.in_tokens == 0 and result.usage.out_tokens is None


@pytest.mark.parametrize(("response", "error", "pattern"), [
    ({"error": "input length exceeds maximum context length"}, ContextOverflow, "context overflow"),
    ({"error": "model does not support thinking"}, UnsupportedOption, "thinking"),
    ({"done": True, "done_reason": "length", "eval_count": 1500}, IncompleteCompletion, "length"),
    ({"done": False}, IncompleteCompletion, "did not stop normally"),
    (TimeoutError("timed out"), OllamaError, "transport failed"),
])
def test_failures_are_recorded_but_never_cached(profile, tmp_path, response, error, pattern):
    cache = SQLiteCache(tmp_path / "calls.sqlite")
    fake = FakeOllama(profile, response)
    adapter = OllamaAdapter(profile, cache=cache, transport=fake)
    with pytest.raises(error, match=pattern):
        adapter.complete(MESSAGES, "regenerate")
    usage, = adapter.calls
    assert usage.purpose == "regenerate" and usage.error and not usage.cache_hit
    assert usage.out_tokens == (1500 if error is IncompleteCompletion and pattern == "length" else None)
    offline = OllamaAdapter(profile, cache=cache, offline=True, transport=no_transport)
    with pytest.raises(OfflineCacheMiss):
        offline.complete(MESSAGES, "regenerate")
    assert not adapter.complete(MESSAGES, "regenerate").usage.cache_hit


def test_identity_failures_prevent_inference(profile):
    fake = FakeOllama(profile)
    adapter = OllamaAdapter(profile, transport=fake)
    fake.version = "0.1.0"
    with pytest.raises(UnsupportedOption, match="Expected Ollama"):
        adapter.complete(MESSAGES, "generate")
    fake.version = profile.ollama_version
    fake.installed[0]["digest"] = "unexpected"
    with pytest.raises(OllamaError, match="does not match pinned digest"):
        adapter.complete(MESSAGES, "generate")
    fake.installed.clear()
    with pytest.raises(OllamaError, match="not installed"):
        adapter.complete(MESSAGES, "generate")
    assert all(path != "/api/chat" for path, _ in fake.requests)
    assert adapter.calls == []


def test_generator_format_repair_and_regeneration_through_adapter(profile, tmp_path):
    task = json.loads(Path("data/tasks/crm/dev.jsonl").read_text(encoding="utf-8").splitlines()[0])
    good = Path(f"typedflow/baselines/manual/{task['task_id'].rsplit('_', 1)[0]}.json").read_text(encoding="utf-8")
    invalid = json.loads(good)
    invalid["transitions"][0]["action"]["tool"] = "unknown_tool"
    cache = SQLiteCache(tmp_path / "generator.sqlite")
    fake = FakeOllama(profile, "not JSON", json.dumps(invalid), good)
    adapter = OllamaAdapter(profile, cache=cache, transport=fake)
    result = Generator(adapter).generate(task, rep=1)
    assert result.valid and result.regenerated and result.spec == json.loads(good)
    assert [usage.purpose for usage in adapter.calls] == ["generate", "format_repair", "regenerate"]
    for path, payload in fake.requests:
        if path == "/api/chat":
            assert payload["format"] == "json" and payload["options"]["seed"] == 4016

    replay = OllamaAdapter(profile, cache=cache, offline=True, transport=no_transport)
    assert Generator(replay).generate(task, rep=1).spec == result.spec
    assert len(replay.calls) == 3 and all(usage.cache_hit for usage in replay.calls)
