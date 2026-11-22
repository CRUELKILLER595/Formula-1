"""Conversational Gemini agent with bounded history and read-only TrackSide tools."""
import os

from ai.conversation import sanitize_history
from ai.prompts import AGENT_SYSTEM_INSTRUCTION
from ai.agent_tools import build_agent_tools


def answer_agent(question: str, history=None, limit: int = 2):
    question = str(question or "").strip()
    if not question:
        raise ValueError("Question cannot be empty.")

    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is not configured.")

    from google import genai
    from google.genai import types

    safe_history = sanitize_history(history)
    contents = [
        types.Content(
            role=item["role"],
            parts=[types.Part.from_text(text=item["text"])],
        )
        for item in safe_history
    ]
    contents.append(
        types.Content(
            role="user",
            parts=[types.Part.from_text(text=question)],
        )
    )

    functions, tool_state = build_agent_tools(default_limit=limit)
    client = genai.Client(api_key=api_key)
    model = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")

    try:
        response = client.models.generate_content(
            model=model,
            contents=contents,
            config=types.GenerateContentConfig(
                system_instruction=AGENT_SYSTEM_INSTRUCTION,
                tools=functions,
                automatic_function_calling=types.AutomaticFunctionCallingConfig(
                    maximum_remote_calls=8,
                ),
                temperature=0.25,
                max_output_tokens=1400,
            ),
        )

        answer = (response.text or "").strip()
        if not answer:
            answer = (
                "I couldn't produce a text answer from the available F1 records. "
                "Try narrowing the question to a driver, team, season, race, or circuit."
            )

        return {
            "answer": answer,
            "sources": tool_state["sources"],
            "tools_used": tool_state["tools_used"],
        }
    finally:
        client.close()
