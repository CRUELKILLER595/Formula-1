"""Compatibility wrapper for AI driver summaries."""
from ai.llm import generate_text
from ai.prompts import SYSTEM_INSTRUCTION


def generate_driver_summary(client, driver):
    facts = '\n'.join(
        f'{key}: {driver.get(key, "")}'
        for key in ['name', 'team', 'nationality', 'championships', 'wins', 'podiums', 'elo', 'elo_history']
    )
    prompt = (
        'Write a short Formula 1 driver overview, strengths, and recent performance. '
        'Use only the supplied facts; do not invent statistics. Maximum 120 words.\n\n'
        + facts
    )
    return generate_text(prompt, SYSTEM_INSTRUCTION)
