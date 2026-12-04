"""HTTP endpoints for TrackSide's browser-recorded voice assistant."""
from __future__ import annotations

import asyncio
from flask import Blueprint, Response, jsonify, request

voice_bp = Blueprint("voice", __name__)
MAX_AUDIO_BYTES = 8 * 1024 * 1024
SUPPORTED_LANGUAGES = {"en-IN", "hi-IN", "kn-IN"}


@voice_bp.get("/api/voice/health")
def voice_health():
    return jsonify({
        "success": True,
        "service": "trackside-voice",
        "languages": sorted(SUPPORTED_LANGUAGES),
        "input": "local-faster-whisper",
        "output": "edge-tts-with-browser-fallback",
    })


@voice_bp.post("/api/voice/transcribe")
def voice_transcribe():
    upload = request.files.get("audio")
    if upload is None:
        return jsonify({"success": False, "message": "Audio recording is required."}), 400

    language = str(request.form.get("language", "en-IN")).strip()
    if language not in SUPPORTED_LANGUAGES:
        return jsonify({"success": False, "message": "Unsupported language."}), 400

    audio_bytes = upload.stream.read(MAX_AUDIO_BYTES + 1)
    if not audio_bytes:
        return jsonify({"success": False, "message": "The recording was empty."}), 400
    if len(audio_bytes) > MAX_AUDIO_BYTES:
        return jsonify({"success": False, "message": "Recording is too large (maximum 8 MB)."}), 413

    try:
        from services.voice_speech import transcribe_audio_bytes
        result = transcribe_audio_bytes(
            audio_bytes,
            language=language,
            filename=upload.filename,
            content_type=upload.content_type,
        )
        transcript = str(result.get("text") or "").strip()
        if not transcript:
            return jsonify({"success": False, "message": "I couldn't hear clear words. Please try again."}), 422
        return jsonify({"success": True, **result})
    except ValueError as exc:
        return jsonify({"success": False, "message": str(exc)}), 400
    except Exception as exc:
        from services.voice_speech import SpeechEngineUnavailable
        if isinstance(exc, SpeechEngineUnavailable):
            return jsonify({"success": False, "message": str(exc)}), 503
        return jsonify({"success": False, "message": "Speech transcription failed. Please try again."}), 500


@voice_bp.post("/api/voice/speak")
def voice_speak():
    payload = request.get_json(silent=True) or {}
    text = str(payload.get("text") or "").strip()
    language = str(payload.get("language") or "en-IN").strip()
    if not text:
        return jsonify({"success": False, "message": "Text is required."}), 400
    if len(text) > 4000:
        return jsonify({"success": False, "message": "Text is too long (maximum 4000 characters)."}), 400
    if language not in SUPPORTED_LANGUAGES:
        return jsonify({"success": False, "message": "Unsupported language."}), 400

    try:
        from services.voice_speech import synthesize_audio_bytes
        audio = asyncio.run(synthesize_audio_bytes(text, language))
        return Response(
            audio,
            mimetype="audio/mpeg",
            headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"},
        )
    except Exception as exc:
        from services.voice_speech import SpeechEngineUnavailable
        if isinstance(exc, SpeechEngineUnavailable):
            return jsonify({"success": False, "message": str(exc)}), 503
        return jsonify({"success": False, "message": "Speech synthesis failed."}), 500
