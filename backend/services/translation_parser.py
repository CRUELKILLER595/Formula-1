"""Strict parser for the JSON shape expected from TrackSide page translation."""
from __future__ import annotations

import json
from typing import Any


def parse_translations(raw: str, expected_count: int) -> list[str]:
    text = str(raw or "").strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[-1]
        if text.endswith("```"):
            text = text[:-3].strip()

    decoder = json.JSONDecoder()
    parsed: Any = None
    for start, char in enumerate(text):
        if char not in "[{":
            continue
        try:
            parsed, _end = decoder.raw_decode(text[start:])
            break
        except json.JSONDecodeError:
            continue

    values = parsed.get("translations") if isinstance(parsed, dict) else parsed
    if not isinstance(values, list) or len(values) != expected_count:
        raise ValueError("The translation provider returned an invalid translation list.")
    if any(not isinstance(item, str) for item in values):
        raise ValueError("The translation provider returned non-text items.")
    return [item.strip() for item in values]
