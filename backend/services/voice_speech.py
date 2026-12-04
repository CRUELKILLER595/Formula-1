"""TrackSide speech helpers adapted from the uploaded CropMandi voice assistant.

Input speech is transcribed locally with faster-whisper. Spoken responses use
Edge neural TTS; the React client falls back to installed browser voices.
"""
from __future__ import annotations

import os
import tempfile
import threading
from pathlib import Path
from typing import Any

MODEL_NAME = os.getenv("TRACKSIDE_WHISPER_MODEL", "base").strip() or "base"
DEFAULT_CACHE_ROOT = Path(__file__).resolve().parents[1] / ".cache" / "whisper"
CACHE_ROOT = Path(os.getenv("TRACKSIDE_WHISPER_CACHE", str(DEFAULT_CACHE_ROOT))).expanduser()

LANGUAGE_CODES = {
    "en": "en", "en-in": "en", "en-us": "en",
    "hi": "hi", "hi-in": "hi",
    "kn": "kn", "kn-in": "kn",
}
TTS_VOICES = {
    "en": "en-IN-NeerjaNeural",
    "hi": "hi-IN-SwaraNeural",
    "kn": "kn-IN-SapnaNeural",
}

_model: Any = None
_model_lock = threading.Lock()


class SpeechEngineUnavailable(RuntimeError):
    """Raised if a speech dependency, model or remote TTS service is unavailable."""


def language_code(language: str | None) -> str:
    normalized = str(language or "en-IN").strip().lower()
    return LANGUAGE_CODES.get(normalized, LANGUAGE_CODES.get(normalized.split("-")[0], "en"))


def _get_whisper_model():
    global _model
    if _model is not None:
        return _model
    with _model_lock:
        if _model is not None:
            return _model
        try:
            from faster_whisper import WhisperModel
        except ImportError as exc:
            raise SpeechEngineUnavailable(
                "Local speech recognition is not installed. Install the TrackSide voice requirements."
            ) from exc
        try:
            CACHE_ROOT.mkdir(parents=True, exist_ok=True)
            _model = WhisperModel(
                MODEL_NAME,
                device="cpu",
                compute_type="int8",
                cpu_threads=max(1, min(4, os.cpu_count() or 2)),
                download_root=str(CACHE_ROOT),
            )
        except Exception as exc:
            raise SpeechEngineUnavailable(
                f"The local speech model '{MODEL_NAME}' could not be loaded. The first request may need internet to download it."
            ) from exc
    return _model


def _audio_suffix(filename: str | None, content_type: str | None) -> str:
    ext = Path(str(filename or "")).suffix.lower()
    if ext in {".webm", ".ogg", ".wav", ".mp3", ".mp4", ".m4a", ".mpeg", ".mpga", ".flac"}:
        return ext
    mime = str(content_type or "").lower()
    if "ogg" in mime:
        return ".ogg"
    if "mp4" in mime or "m4a" in mime:
        return ".mp4"
    if "wav" in mime:
        return ".wav"
    if "mpeg" in mime or "mp3" in mime:
        return ".mp3"
    return ".webm"


def transcribe_audio_bytes(
    audio_bytes: bytes,
    language: str = "en-IN",
    filename: str | None = None,
    content_type: str | None = None,
) -> dict[str, Any]:
    if not audio_bytes:
        raise ValueError("The recording was empty. Please record your question again.")
    model = _get_whisper_model()
    lang = language_code(language)
    tmp_path: str | None = None
    try:
        with tempfile.NamedTemporaryFile(
            prefix="trackside-voice-", suffix=_audio_suffix(filename, content_type), delete=False
        ) as tmp:
            tmp.write(audio_bytes)
            tmp_path = tmp.name
        segments, info = model.transcribe(
            tmp_path,
            language=lang,
            task="transcribe",
            beam_size=3,
            vad_filter=True,
            condition_on_previous_text=False,
        )
        transcript = " ".join(segment.text.strip() for segment in segments).strip()
        return {
            "text": transcript,
            "language": lang,
            "detected_language": getattr(info, "language", lang),
            "language_probability": round(float(getattr(info, "language_probability", 0.0) or 0.0), 3),
            "engine": "faster-whisper-local",
            "model": MODEL_NAME,
        }
    finally:
        if tmp_path:
            try:
                os.remove(tmp_path)
            except OSError:
                pass


async def synthesize_audio_bytes(text: str, language: str = "en-IN") -> bytes:
    try:
        import edge_tts
    except ImportError as exc:
        raise SpeechEngineUnavailable(
            "Multilingual speech output is not installed. Install the TrackSide voice requirements."
        ) from exc

    lang = language_code(language)
    voice = TTS_VOICES.get(lang, TTS_VOICES["en"])
    chunks: list[bytes] = []
    try:
        communicator = edge_tts.Communicate(text=text, voice=voice, rate="+0%", pitch="+0Hz")
        async for chunk in communicator.stream():
            if chunk.get("type") == "audio" and chunk.get("data"):
                chunks.append(chunk["data"])
    except Exception as exc:
        raise SpeechEngineUnavailable(
            "The neural speech service is unavailable. The browser voice fallback can be used instead."
        ) from exc
    audio = b"".join(chunks)
    if not audio:
        raise SpeechEngineUnavailable("The speech service returned no audio.")
    return audio
