"""Multi-provider text and tool-calling layer for TrackSide AI.

Providers are attempted in AI_PROVIDER_ORDER. A provider is eligible only when
its API key is configured. TrackSide tools are allow-listed and read-only.
"""
from __future__ import annotations

import json
import logging
import os
from typing import Any

import requests

LOGGER = logging.getLogger(__name__)
REQUEST_TIMEOUT = (8, 75)
MAX_TOOL_ROUNDS = 8


class ProviderChainError(RuntimeError):
    """Raised when no configured model provider can complete a request."""

    status_code = 503
    code = 503


# The same JSON schema is translated to each vendor's native tool format.
TOOL_SCHEMAS: dict[str, dict[str, Any]] = {
    "lookup_driver": {
        "description": "Retrieve a TrackSide driver profile and stored ELO metrics. Use for precise driver data and ELO.",
        "properties": {"driver": {"type": "string", "description": "Driver full name, three-letter code, or stored document ID."}},
        "required": ["driver"],
    },
    "compare_drivers": {
        "description": "Compare two drivers using TrackSide profiles, ELO records, and optional season standings.",
        "properties": {
            "driver_a": {"type": "string", "description": "First driver name or code."},
            "driver_b": {"type": "string", "description": "Second driver name or code."},
            "season": {"type": "integer", "description": "Optional championship season; use 0 if not specified."},
        },
        "required": ["driver_a", "driver_b"],
    },
    "get_driver_standings": {
        "description": "Retrieve TrackSide stored driver championship standings for a season.",
        "properties": {"season": {"type": "integer", "description": "Championship year, such as 2025 or 2026."}},
        "required": ["season"],
    },
    "get_constructor_standings": {
        "description": "Retrieve TrackSide stored constructor championship standings for a season.",
        "properties": {"season": {"type": "integer", "description": "Championship year, such as 2025 or 2026."}},
        "required": ["season"],
    },
    "get_race_schedule": {
        "description": "Retrieve the TrackSide stored Formula 1 race schedule for a season.",
        "properties": {"season": {"type": "integer", "description": "Calendar year, such as 2026."}},
        "required": ["season"],
    },
    "get_circuit_details": {
        "description": "Retrieve a TrackSide circuit profile by circuit name, stored ID, or location.",
        "properties": {"circuit": {"type": "string", "description": "Circuit name, document ID, or location."}},
        "required": ["circuit"],
    },
    "get_team_details": {
        "description": "Retrieve a TrackSide team or constructor profile.",
        "properties": {"team": {"type": "string", "description": "Team name or stored document ID."}},
        "required": ["team"],
    },
    "search_f1_knowledge": {
        "description": "Search TrackSide's indexed F1 knowledge, race records and related content.",
        "properties": {
            "query": {"type": "string", "description": "Focused Formula 1 question or search phrase."},
            "limit": {"type": "integer", "description": "Number of matches, from 1 to 4."},
        },
        "required": ["query"],
    },
}

PROVIDER_CONFIG: dict[str, dict[str, str]] = {
    "gemini": {
        "key": "GEMINI_API_KEY",
        "model_env": "GEMINI_MODEL",
        "default_model": "gemini-3.5-flash-lite",
    },
    "openai": {
        "key": "OPENAI_API_KEY",
        "model_env": "OPENAI_MODEL",
        "default_model": "gpt-5.5",
    },
    "groq": {
        "key": "GROQ_API_KEY",
        "model_env": "GROQ_MODEL",
        "default_model": "openai/gpt-oss-120b",
    },
    "openrouter": {
        "key": "OPENROUTER_API_KEY",
        "model_env": "OPENROUTER_MODEL",
        "default_model": "openrouter/free",
    },
    "cloudflare": {
        "key": "CLOUDFLARE_API_TOKEN",
        "model_env": "CLOUDFLARE_MODEL",
        "default_model": "@cf/openai/gpt-oss-120b",
    },
}


def provider_order() -> list[str]:
    raw = os.getenv("AI_PROVIDER_ORDER", "gemini,groq,openrouter,cloudflare,openai")
    requested = [item.strip().lower() for item in raw.split(",") if item.strip()]
    ordered: list[str] = []
    for provider in requested:
        if provider in PROVIDER_CONFIG and provider not in ordered:
            ordered.append(provider)
    for provider in PROVIDER_CONFIG:
        if provider not in ordered:
            ordered.append(provider)
    return ordered


def configured_providers() -> list[str]:
    result = []
    for provider in provider_order():
        key_name = PROVIDER_CONFIG[provider]["key"]
        key = os.getenv(key_name)
        if provider == "cloudflare":
            if key and os.getenv("CLOUDFLARE_ACCOUNT_ID", "").strip():
                result.append(provider)
        elif key and key.strip():
            result.append(provider)
    return result


def _model_for(provider: str) -> str:
    config = PROVIDER_CONFIG[provider]
    return os.getenv(config["model_env"], config["default_model"]).strip()


def _key_for(provider: str) -> str:
    key_name = PROVIDER_CONFIG[provider]["key"]
    return (os.getenv(key_name) or "").strip()


def _openai_tool_definitions() -> list[dict[str, Any]]:
    return [
        {
            "type": "function",
            "function": {
                "name": name,
                "description": schema["description"],
                "parameters": {
                    "type": "object",
                    "properties": schema["properties"],
                    "required": schema["required"],
                    "additionalProperties": False,
                },
            },
        }
        for name, schema in TOOL_SCHEMAS.items()
    ]



def _normalise_history(history: list[dict[str, str]] | None) -> list[dict[str, str]]:
    """Convert the TrackSide sanitizer's roles to common assistant/user roles."""
    messages: list[dict[str, str]] = []
    for item in history or []:
        role = str(item.get("role") or "").lower()
        content = str(item.get("text") or "").strip()
        if not content:
            continue
        messages.append({
            "role": "assistant" if role in ("assistant", "model") else "user",
            "content": content,
        })
    return messages


def _content_to_text(content: Any) -> str:
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        return "\n".join(
            str(item.get("text") or "")
            for item in content
            if isinstance(item, dict) and item.get("type") in ("text", "output_text")
        ).strip()
    return ""


def _execute_tool_call(tool_map: dict[str, Any], name: str, arguments: Any) -> str:
    """Execute only registered TrackSide read-only functions and known arguments."""
    if name not in TOOL_SCHEMAS or name not in tool_map:
        return json.dumps({"ok": False, "error": f"Tool '{name}' is not available."})
    if isinstance(arguments, str):
        try:
            arguments = json.loads(arguments or "{}")
        except json.JSONDecodeError:
            return json.dumps({"ok": False, "error": "Tool arguments were not valid JSON."})
    if not isinstance(arguments, dict):
        return json.dumps({"ok": False, "error": "Tool arguments must be a JSON object."})

    allowed = set(TOOL_SCHEMAS[name]["properties"])
    safe_arguments = {key: value for key, value in arguments.items() if key in allowed}
    try:
        return str(tool_map[name](**safe_arguments))
    except Exception as exc:  # A tool failure is returned to the model, not executed elsewhere.
        LOGGER.warning("TrackSide tool %s failed: %s", name, exc)
        return json.dumps({"ok": False, "error": f"TrackSide data tool '{name}' failed."})


def _post_json(url: str, headers: dict[str, str], payload: dict[str, Any]) -> dict[str, Any]:
    response = requests.post(url, headers=headers, json=payload, timeout=REQUEST_TIMEOUT)
    if not response.ok:
        body = response.text[:1200]
        raise RuntimeError(f"Provider HTTP {response.status_code}: {body}")
    try:
        return response.json()
    except ValueError as exc:
        raise RuntimeError("Provider returned a non-JSON response.") from exc


def _openai_compatible_call(
    provider: str,
    model: str,
    messages: list[dict[str, Any]],
    tool_map: dict[str, Any],
    use_tools: bool,
) -> str:
    key = _key_for(provider)
    cloudflare_account = os.getenv("CLOUDFLARE_ACCOUNT_ID", "").strip()
    urls = {
        "openai": "https://api.openai.com/v1/chat/completions",
        "groq": "https://api.groq.com/openai/v1/chat/completions",
        "openrouter": "https://openrouter.ai/api/v1/chat/completions",
        "cloudflare": f"https://api.cloudflare.com/client/v4/accounts/{cloudflare_account}/ai/v1/chat/completions",
    }
    headers = {"Content-Type": "application/json"}
    if key:
        headers["Authorization"] = f"Bearer {key}"
    if provider == "openrouter":
        headers["HTTP-Referer"] = os.getenv("OPENROUTER_SITE_URL", "http://localhost:8080")
        headers["X-Title"] = "TrackSide F1 Assistant"
    if provider == "cloudflare":
        headers["Authorization"] = f"Bearer {key}"
    active_messages = [dict(message) for message in messages]
    tools = _openai_tool_definitions() if use_tools and tool_map else []
    for _ in range(MAX_TOOL_ROUNDS + 1):
        payload: dict[str, Any] = {
            "model": model,
            "messages": active_messages,
        }
        if provider == "openai":
            payload["max_completion_tokens"] = 1400
        else:
            payload["max_tokens"] = 1400
        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = "auto"

        data = _post_json(urls[provider], headers, payload)
        choices = data.get("choices") or []
        if not choices:
            raise RuntimeError("Provider returned no completion choices.")
        message = choices[0].get("message") or {}
        tool_calls = message.get("tool_calls") or []
        if not tool_calls:
            answer = _content_to_text(message.get("content"))
            if not answer:
                raise RuntimeError("Provider returned an empty answer.")
            return answer

        active_messages.append({
            "role": "assistant",
            "content": message.get("content"),
            "tool_calls": tool_calls,
        })
        if not tools:
            raise RuntimeError("Provider attempted a tool call when tools were disabled.")
        for call in tool_calls:
            function = call.get("function") or {}
            result = _execute_tool_call(
                tool_map,
                str(function.get("name") or ""),
                function.get("arguments") or "{}",
            )
            active_messages.append({
                "role": "tool",
                "tool_call_id": call.get("id") or "missing-tool-call-id",
                "content": result,
            })
    raise RuntimeError("Provider exceeded the maximum TrackSide tool-call rounds.")



def _gemini_call(
    model: str,
    messages: list[dict[str, str]],
    system_instruction: str,
    tool_functions: list[Any],
) -> str:
    from google import genai
    from google.genai import types

    api_key = _key_for("gemini")
    client = genai.Client(api_key=api_key)
    contents = [
        types.Content(
            role="model" if item["role"] == "assistant" else "user",
            parts=[types.Part.from_text(text=item["content"])],
        )
        for item in messages
    ]
    config_values: dict[str, Any] = {
        "system_instruction": system_instruction,
        "temperature": 0.25,
        "max_output_tokens": 1400,
    }
    if tool_functions:
        config_values["tools"] = tool_functions
        config_values["automatic_function_calling"] = types.AutomaticFunctionCallingConfig(
            maximum_remote_calls=MAX_TOOL_ROUNDS,
        )
    try:
        response = client.models.generate_content(
            model=model,
            contents=contents,
            config=types.GenerateContentConfig(**config_values),
        )
        answer = (response.text or "").strip()
        if not answer:
            raise RuntimeError("Gemini returned an empty answer.")
        return answer
    finally:
        client.close()


def _call_provider(
    provider: str,
    model: str,
    messages: list[dict[str, str]],
    system_instruction: str,
    tool_functions: list[Any],
) -> str:
    use_tools = bool(tool_functions)
    tool_map = {function.__name__: function for function in tool_functions}
    if provider == "gemini":
        return _gemini_call(model, messages, system_instruction, tool_functions)

    openai_messages: list[dict[str, Any]] = [
        {"role": "system", "content": system_instruction},
        *messages,
    ]
    return _openai_compatible_call(provider, model, openai_messages, tool_map, use_tools)



def requires_trackside_lookup(question: str) -> bool:
    """Require retrieval for questions about platform-held metrics and records."""
    import re

    patterns = (
        r"\belo\b",
        r"\b(?:driver|peak|elo) rating(?:s| history)?\b",
        r"\b(?:driver) (?:stats|statistics|history)\b",
        r"\b(?:driver|constructor|team) standings\b",
        r"\bstandings (?:for|in)\s+20\d{2}\b",
        r"\b(?:race|grand prix) results?\b",
        r"\b(?:race )?schedule (?:for|in|of)\s+20\d{2}\b",
        r"\bcalendar (?:for|in|of)\s+20\d{2}\b",
        r"\bcompare\b",
        r"\bcomparison\b",
        r"\b(?:driver|team|circuit) (?:profile|stats|statistics|record)\b",
        r"\bwho won (?:the )?(?:20\d{2} )?(?:grand prix|race)\b",
        r"\bhow many (?:wins|podiums|championships|points)\b",
    )
    lowered = str(question or "").lower()
    return any(re.search(pattern, lowered) for pattern in patterns)

def generate_with_fallback(
    prompt: str,
    system_instruction: str | None = None,
    history: list[dict[str, str]] | None = None,
    tool_functions: list[Any] | None = None,
    tool_activity: dict[str, int] | None = None,
    require_tool_use: bool = False,
) -> dict[str, Any]:
    """Generate a response using configured providers in fallback order."""
    configured = configured_providers()
    if not configured:
        raise ProviderChainError(
            "No AI provider API key is configured. Set GEMINI_API_KEY or another provider key."
        )

    messages = _normalise_history(history)
    messages.append({"role": "user", "content": str(prompt or "").strip()})
    if not messages[-1]["content"]:
        raise ValueError("Prompt cannot be empty.")

    failures: list[str] = []
    tried: list[str] = []
    for provider in configured:
        model = _model_for(provider)
        tried.append(provider)
        try:
            tool_calls_before = int((tool_activity or {}).get("count", 0))
            answer = _call_provider(
                provider,
                model,
                messages,
                system_instruction or "You are a helpful assistant.",
                tool_functions or [],
            )
            tool_calls_after = int((tool_activity or {}).get("count", 0))
            if require_tool_use and tool_functions and tool_calls_after <= tool_calls_before:
                raise RuntimeError("Provider answered without retrieving the required TrackSide data.")
            return {
                "text": answer,
                "provider": provider,
                "model": model,
                "fallback_used": bool(failures) or provider != configured[0],
                "providers_tried": tried,
                "provider_failures": failures,
            }
        except Exception as exc:
            failures.append(provider)
            LOGGER.warning("TrackSide AI provider %s failed (%s): %s", provider, model, exc)

    tried_text = ", ".join(tried) or "none"
    raise ProviderChainError(
        "All configured AI providers failed (" + tried_text + "). "
        "Please retry or check provider availability and API configuration."
    )


def generate_text_with_fallback(prompt: str, system_instruction: str | None = None) -> dict[str, Any]:
    """Text-only helper used by the data-grounded driver summary endpoint."""
    return generate_with_fallback(
        prompt=prompt,
        system_instruction=system_instruction,
        history=None,
        tool_functions=None,
    )
