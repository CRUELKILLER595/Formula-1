import json

import pytest

from ai import providers


def test_provider_order_is_deterministic(monkeypatch):
    monkeypatch.setenv("AI_PROVIDER_ORDER", "openai,gemini,openai,not-a-provider")
    assert providers.provider_order()[:2] == ["openai", "gemini"]


def test_missing_keys_skip_optional_providers(monkeypatch):
    for key in ("GEMINI_API_KEY", "OPENAI_API_KEY", "ANTHROPIC_API_KEY", "XAI_API_KEY", "HF_TOKEN", "HUGGINGFACEHUB_API_TOKEN"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("OPENAI_API_KEY", "test-openai-key")
    monkeypatch.setenv("HF_TOKEN", "test-hf-key")
    monkeypatch.setenv("AI_PROVIDER_ORDER", "gemini,openai,anthropic,xai,huggingface")
    assert providers.configured_providers() == ["openai", "huggingface"]


def test_tool_execution_is_allow_listed_and_filters_extra_arguments():
    calls = []

    def lookup_driver(driver):
        calls.append(driver)
        return json.dumps({"found": True, "driver": driver})

    output = providers._execute_tool_call(
        {"lookup_driver": lookup_driver},
        "lookup_driver",
        '{"driver":"VER","unexpected":"ignored"}',
    )
    assert json.loads(output)["driver"] == "VER"
    assert calls == ["VER"]

    denied = json.loads(providers._execute_tool_call({}, "delete_firestore_document", {}))
    assert denied["ok"] is False


def test_provider_chain_falls_back_when_primary_fails(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "gemini-test")
    monkeypatch.setenv("OPENAI_API_KEY", "openai-test")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("XAI_API_KEY", raising=False)
    monkeypatch.delenv("HF_TOKEN", raising=False)
    monkeypatch.setenv("AI_PROVIDER_ORDER", "gemini,openai")
    calls = []

    def fake_call(provider, model, messages, system_instruction, tool_functions):
        calls.append(provider)
        if provider == "gemini":
            raise RuntimeError("simulated model unavailable")
        return "TrackSide fallback response"

    monkeypatch.setattr(providers, "_call_provider", fake_call)
    result = providers.generate_with_fallback("Explain DRS", "System")

    assert calls == ["gemini", "openai"]
    assert result["text"] == "TrackSide fallback response"
    assert result["provider"] == "openai"
    assert result["fallback_used"] is True
    assert result["providers_tried"] == ["gemini", "openai"]


def test_all_provider_failures_return_503(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "gemini-test")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("XAI_API_KEY", raising=False)
    monkeypatch.delenv("HF_TOKEN", raising=False)
    monkeypatch.setenv("AI_PROVIDER_ORDER", "gemini")

    def always_fail(*args, **kwargs):
        raise RuntimeError("simulated outage")

    monkeypatch.setattr(providers, "_call_provider", always_fail)
    with pytest.raises(providers.ProviderChainError) as error:
        providers.generate_with_fallback("Explain DRS", "System")
    assert error.value.status_code == 503


def test_platform_data_question_fails_over_when_model_skips_tools(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "gemini-test")
    monkeypatch.setenv("OPENAI_API_KEY", "openai-test")
    monkeypatch.setenv("AI_PROVIDER_ORDER", "gemini,openai")
    calls = []
    tool_activity = {"count": 0}

    def fake_call(provider, model, messages, system_instruction, tool_functions):
        calls.append(provider)
        if provider == "gemini":
            return "The current rating is probably around 2000."  # no data tool executed
        tool_activity["count"] += 1
        return "The stored rating is 2034 [S1]."

    monkeypatch.setattr(providers, "_call_provider", fake_call)
    result = providers.generate_with_fallback(
        "What is Verstappen's ELO rating?",
        "System",
        tool_functions=[lambda: None],
        tool_activity=tool_activity,
        require_tool_use=True,
    )
    assert calls == ["gemini", "openai"]
    assert result["provider"] == "openai"
    assert result["fallback_used"] is True


def test_trackside_lookup_intent_detection():
    from ai.providers import requires_trackside_lookup

    assert requires_trackside_lookup("What is Max Verstappen's ELO rating?")
    assert requires_trackside_lookup("Show the 2025 driver standings")
    assert requires_trackside_lookup("Compare Lando Norris and Oscar Piastri")
    assert not requires_trackside_lookup("Explain how DRS worked before 2026")


def test_openai_tool_call_round_trip(monkeypatch):
    calls = []

    class FakeResponse:
        ok = True
        text = ""
        def __init__(self, payload):
            self.payload = payload
        def json(self):
            return self.payload

    payloads = [
        {"choices": [{"message": {"content": None, "tool_calls": [
            {"id": "call-1", "function": {"name": "lookup_driver", "arguments": '{"driver":"VER"}'}}
        ]}}]},
        {"choices": [{"message": {"content": "Max Verstappen's stored profile was retrieved [S1]."}}]},
    ]

    def fake_post(url, headers, json, timeout):
        calls.append({"url": url, "payload": json})
        return FakeResponse(payloads.pop(0))

    monkeypatch.setattr(providers.requests, "post", fake_post)
    tool_calls = []
    def lookup_driver(driver):
        tool_calls.append(driver)
        return '{"found":true,"driver":{"name":"Max Verstappen","elo":2034}}'

    answer = providers._openai_compatible_call(
        "openai",
        "gpt-5.5",
        [{"role": "system", "content": "System"}, {"role": "user", "content": "ELO?"}],
        {"lookup_driver": lookup_driver},
        True,
    )
    assert "retrieved" in answer
    assert tool_calls == ["VER"]
    assert calls[1]["payload"]["messages"][-1]["role"] == "tool"
    assert "2034" in calls[1]["payload"]["messages"][-1]["content"]


def test_anthropic_tool_call_round_trip(monkeypatch):
    calls = []

    class FakeResponse:
        ok = True
        text = ""
        def __init__(self, payload):
            self.payload = payload
        def json(self):
            return self.payload

    payloads = [
        {"content": [{"type": "tool_use", "id": "tool-1", "name": "lookup_driver", "input": {"driver": "VER"}}]},
        {"content": [{"type": "text", "text": "The stored ELO is 2034 [S1]."}]},
    ]

    def fake_post(url, headers, json, timeout):
        calls.append({"url": url, "payload": json})
        return FakeResponse(payloads.pop(0))

    monkeypatch.setattr(providers.requests, "post", fake_post)
    answer = providers._anthropic_call(
        "claude-sonnet-5-5",
        "System",
        [{"role": "user", "content": "ELO?"}],
        {"lookup_driver": lambda driver: '{"elo":2034}'},
        True,
    )
    assert answer == "The stored ELO is 2034 [S1]."
    assert calls[0]["url"].endswith("/v1/messages")
    assert calls[1]["payload"]["messages"][-1]["content"][0]["type"] == "tool_result"


def test_no_configured_provider_returns_503(monkeypatch):
    for key in ("GEMINI_API_KEY", "OPENAI_API_KEY", "ANTHROPIC_API_KEY", "XAI_API_KEY", "HF_TOKEN", "HUGGINGFACEHUB_API_TOKEN"):
        monkeypatch.delenv(key, raising=False)
    with pytest.raises(providers.ProviderChainError) as error:
        providers.generate_with_fallback("Explain F1", "System")
    assert error.value.status_code == 503
