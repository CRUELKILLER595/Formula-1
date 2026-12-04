"""Backward-compatible text-generation facade using the configured provider chain."""
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parents[1]
load_dotenv(BACKEND_DIR / '.env')


def generate_text_with_metadata(prompt, system_instruction=None):
    from ai.providers import generate_text_with_fallback

    return generate_text_with_fallback(prompt, system_instruction)


def generate_text(prompt, system_instruction=None):
    """Preserve the legacy string return value used by existing callers."""
    return generate_text_with_metadata(prompt, system_instruction)["text"]
