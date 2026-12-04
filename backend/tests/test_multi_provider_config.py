import os
from unittest.mock import patch

from ai import providers


def test_default_order_contains_only_five_cloud_providers():
    with patch.dict(os.environ, {}, clear=True):
        assert providers.provider_order() == [
            "gemini", "groq", "openrouter", "cloudflare", "openai"
        ]
        assert set(providers.PROVIDER_CONFIG) == {
            "gemini", "groq", "openrouter", "cloudflare", "openai"
        }


def test_keyed_providers_only_enabled_when_configured():
    env = {
        "AI_PROVIDER_ORDER": "gemini,groq,openrouter,cloudflare,openai",
        "GEMINI_API_KEY": "g",
        "GROQ_API_KEY": "gr",
        "OPENROUTER_API_KEY": "or",
        "CLOUDFLARE_API_TOKEN": "cf",
        "CLOUDFLARE_ACCOUNT_ID": "acct",
        "OPENAI_API_KEY": "",
    }
    with patch.dict(os.environ, env, clear=True):
        assert providers.configured_providers() == [
            "gemini", "groq", "openrouter", "cloudflare"
        ]


def test_cloudflare_endpoint_includes_account_and_bearer():
    calls = []

    def fake(url, headers, payload):
        calls.append((url, headers, payload))
        return {"choices": [{"message": {"content": "Cloudflare works"}}]}

    with (
        patch.dict(os.environ, {"CLOUDFLARE_ACCOUNT_ID": "acct-123"}, clear=False),
        patch.object(providers, "_key_for", return_value="secret"),
        patch.object(providers, "_post_json", side_effect=fake),
    ):
        answer = providers._openai_compatible_call(
            "cloudflare",
            "@cf/openai/gpt-oss-120b",
            [{"role": "user", "content": "hi"}],
            {},
            False,
        )

    assert answer == "Cloudflare works"
    assert calls[0][0] == (
        "https://api.cloudflare.com/client/v4/accounts/acct-123/ai/v1/chat/completions"
    )
    assert calls[0][1]["Authorization"] == "Bearer secret"
