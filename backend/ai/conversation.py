"""Safe, bounded conversation-context normalization for the TrackSide agent."""

MAX_HISTORY_MESSAGES = 12
MAX_MESSAGE_CHARS = 2400
MAX_HISTORY_CHARS = 12000


def sanitize_history(history):
    """Return only recent user/assistant text turns in Gemini's role format.

    Client-supplied system/tool messages are deliberately discarded. History is
    conversational context only; factual claims must still be checked through
    the TrackSide read-only tools.
    """
    if not isinstance(history, list):
        return []

    clean = []
    for item in history[-MAX_HISTORY_MESSAGES:]:
        if not isinstance(item, dict):
            continue

        role = str(item.get("role", "")).strip().lower()
        if role == "user":
            gemini_role = "user"
        elif role in {"assistant", "model"}:
            gemini_role = "model"
        else:
            continue

        value = item.get("content")
        if value is None:
            value = item.get("text", "")
        if not isinstance(value, str):
            continue

        value = value.strip()
        if not value:
            continue

        clean.append({
            "role": gemini_role,
            "text": value[:MAX_MESSAGE_CHARS],
        })

    # Keep the newest turns within a bounded prompt budget.
    total = 0
    bounded = []
    for item in reversed(clean):
        size = len(item["text"])
        if total + size > MAX_HISTORY_CHARS:
            remaining = MAX_HISTORY_CHARS - total
            if remaining <= 0:
                break
            item = {**item, "text": item["text"][-remaining:]}
            size = len(item["text"])
        bounded.append(item)
        total += size

    return list(reversed(bounded))
