"""Hybrid TrackSide AI agent with read-only platform-data tools and provider failover."""
from __future__ import annotations

import logging
import re
from functools import wraps

from ai.conversation import sanitize_history
from ai.prompts import AGENT_SYSTEM_INSTRUCTION
from ai.providers import generate_with_fallback, requires_trackside_lookup

LOGGER = logging.getLogger(__name__)


def clean_user_facing_answer(value: str) -> str:
    """Remove internal retrieval artifacts from the assistant's final prose."""
    text = str(value or "").replace("\r\n", "\n").replace("\r", "\n")
    # Source IDs are for internal grounding only; never expose them in chat.
    text = re.sub(
        r"\s*\[(?:S\d+(?:\s*[-–,]\s*S?\d+)*(?:\s*,\s*S\d+)*)\]",
        "",
        text,
        flags=re.IGNORECASE,
    )

    lines = text.split("\n")
    kept: list[str] = []
    for line in lines:
        stripped = line.strip()
        plain = re.sub(r"^#{1,6}\s*", "", stripped)
        plain = re.sub(r"^[*_]{1,2}|[*_]{1,2}$", "", plain).strip()
        if re.match(r"^(?:sources?|references?|citations?)(?:\s*\(\d+\))?\s*:?$", plain, re.I):
            break
        if re.search(
            r"responses are generated using .*indexed formula 1 data|"
            r"verify important statistics against their original sources",
            plain,
            re.I,
        ):
            continue
        kept.append(line)

    text = "\n".join(kept)

    # Some model responses append UI/tool shortcut labels as a plain-text footer.
    # Drop that footer only when the entire trailing line consists of known actions.
    action_tokens = (
        "getraceschedule",
        "getdriverstandings",
        "getconstructorstandings",
        "searchf1knowledge",
    )
    cleaned_lines = text.split("\n")
    if cleaned_lines:
        tail = cleaned_lines[-1].strip().lower()
        compact = re.sub(r"[^a-z0-9]", "", tail)
        cursor = 0
        while cursor < len(compact):
            match = next((token for token in action_tokens if compact.startswith(token, cursor)), None)
            if not match:
                break
            cursor += len(match)
        if compact and cursor == len(compact):
            cleaned_lines.pop()
            text = "\n".join(cleaned_lines)

    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    return text


def answer_agent(question: str, history=None, limit: int = 2):
    question = str(question or "").strip()
    if not question:
        raise ValueError("Question cannot be empty.")

    safe_history = sanitize_history(history)
    tool_functions = []
    tool_state = {"sources": [], "tools_used": []}
    tool_activity = {"count": 0}
    tool_warning = None

    # A Firestore/Chroma outage must not prevent normal general-purpose AI answers.
    # When the tools are available, all providers receive the same allow-listed tools.
    try:
        from ai.agent_tools import build_agent_tools

        original_functions, tool_state = build_agent_tools(default_limit=limit)
        # Count every execution separately while preserving each callable's name,
        # docstring and signature for Gemini's automatic function declaration.
        for original in original_functions:
            @wraps(original)
            def counted_tool(*args, _function=original, **kwargs):
                tool_activity["count"] += 1
                return _function(*args, **kwargs)
            tool_functions.append(counted_tool)
    except Exception as exc:
        tool_warning = "TrackSide's stored-data tools are temporarily unavailable."
        LOGGER.warning("TrackSide data tools could not be initialised: %s", exc)

    system_instruction = AGENT_SYSTEM_INSTRUCTION
    if tool_warning:
        system_instruction += (
            "\n\nIMPORTANT TOOL AVAILABILITY NOTE: " + tool_warning + " "
            "Answer general F1 questions normally, but do not invent or estimate "
            "TrackSide ELO ratings, stored statistics, standings, results, or schedules. "
            "Tell the user when a requested platform record cannot be retrieved."
        )

    result = generate_with_fallback(
        prompt=question,
        system_instruction=system_instruction,
        history=safe_history,
        tool_functions=tool_functions,
        tool_activity=tool_activity,
        require_tool_use=requires_trackside_lookup(question),
    )

    answer = clean_user_facing_answer(result.get("text") or "")
    if not answer:
        raise RuntimeError("The configured AI provider returned an empty answer.")

    return {
        "answer": answer,
        "sources": tool_state["sources"],
        "tools_used": tool_state["tools_used"],
        "provider": result.get("provider"),
        "model": result.get("model"),
        "fallback_used": bool(result.get("fallback_used")),
        "providers_tried": result.get("providers_tried", []),
    }
