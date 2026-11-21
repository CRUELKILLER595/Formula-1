"""Gemini text generation using the official Google Gen AI Python SDK."""
import os
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parents[1]
load_dotenv(BACKEND_DIR / '.env')


def generate_text(prompt, system_instruction=None):
    api_key = os.getenv('GEMINI_API_KEY')
    if not api_key:
        raise RuntimeError('GEMINI_API_KEY is not configured in backend/.env')

    from google import genai
    from google.genai import types

    client = genai.Client(api_key=api_key)
    model = os.getenv('GEMINI_MODEL', 'gemini-3.8-flash')
    try:
        response = client.models.generate_content(
            model=model,
            contents=prompt,
            config=types.GenerateContentConfig(
                system_instruction=system_instruction,
                temperature=0.2,
                max_output_tokens=900,
            ),
        )
        answer = (response.text or '').strip()
        if not answer:
            raise RuntimeError('Gemini returned an empty text response.')
        return answer
    finally:
        client.close()
