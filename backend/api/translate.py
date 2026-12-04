"""Translate batches of visible TrackSide page text using configured AI providers."""
from __future__ import annotations

import json
import logging

from flask import Blueprint, jsonify, request

from services.translation_parser import parse_translations


translate_bp = Blueprint("translate", __name__)
LOGGER = logging.getLogger(__name__)

TARGET_LANGUAGES = {
    "en": "English",
    "hi": "Hindi",
    "kn": "Kannada",
    "es": "Spanish",
    "fr": "French",
    "de": "German",
    "pt": "Portuguese",
    "ja": "Japanese",
    "zh": "Simplified Chinese",
    "ar": "Arabic",
}
MAX_ITEMS = 20
MAX_TOTAL_CHARS = 5000
MAX_ITEM_CHARS = 2000



@translate_bp.post("/api/translate")
def translate_page_text():
    payload = request.get_json(silent=True) or {}
    target_code = str(payload.get("target_language") or "").strip().lower()
    target_name = TARGET_LANGUAGES.get(target_code)
    texts = payload.get("texts")

    if not target_name:
        return jsonify({"success": False, "message": "Choose a supported target language."}), 400
    if not isinstance(texts, list) or not 1 <= len(texts) <= MAX_ITEMS:
        return jsonify({"success": False, "message": f"Send between 1 and {MAX_ITEMS} text snippets."}), 400

    normalized: list[str] = []
    for item in texts:
        if not isinstance(item, str):
            return jsonify({"success": False, "message": "Every text snippet must be a string."}), 400
        value = item.strip()
        if not value or len(value) > MAX_ITEM_CHARS:
            return jsonify({"success": False, "message": "A text snippet is empty or exceeds the size limit."}), 400
        normalized.append(value)

    if sum(map(len, normalized)) > MAX_TOTAL_CHARS:
        return jsonify({"success": False, "message": "The translation batch is too large."}), 413

    prompt = json.dumps(
        {"target_language": target_name, "texts": normalized},
        ensure_ascii=False,
    )
    system_instruction = (
        "You are a professional website translator. Detect the source language automatically. "
        f"Translate every input string into {target_name}. Preserve each string's meaning, tone, "
        "punctuation, numbers, HTML entities, Formula 1 driver/team/circuit names, and technical "
        "terms where they are proper names. Do not summarize, explain, add headings, or combine "
        "strings. Return only valid JSON in exactly this shape: "
        '{"translations":["translation 1","translation 2"]}. '
        "The output array must have exactly the same number of strings and the same order as the input."
    )

    try:
        # Import lazily so the Flask app can still boot while the optional AI
        # provider package is being configured; the endpoint reports a clear
        # service error if it is unavailable.
        from ai.providers import generate_text_with_fallback
        result = generate_text_with_fallback(prompt, system_instruction=system_instruction)
        translations = parse_translations(result.get("text", ""), len(normalized))
    except ValueError as exc:
        LOGGER.warning("Page translation output could not be parsed: %s", exc)
        return jsonify({"success": False, "message": "The translation service returned an invalid response. Please retry."}), 502
    except Exception:
        LOGGER.exception("TrackSide page translation failed")
        return jsonify({"success": False, "message": "Translation is temporarily unavailable. Check your configured AI providers and retry."}), 503

    return jsonify({
        "success": True,
        "target_language": target_code,
        "translations": translations,
    })
