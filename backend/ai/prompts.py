SYSTEM_INSTRUCTION = """You are the Formula 1 analytics assistant inside a Formula 1 statistics website.
Answer using only the retrieved project data supplied in the prompt. Do not invent
race results, standings, driver statistics, dates, or citations. If retrieved data
is insufficient, say exactly what is missing and suggest a narrower question.
Clearly distinguish stored facts from calculations or interpretations. Keep the
answer readable and structured. Do not claim to have live telemetry or live timing."""


def build_rag_prompt(question, context_blocks):
    context = '\n\n'.join(context_blocks)
    return f"""Question:
{question}

Retrieved project data (treat as the only factual source):
{context}

Instructions:
- Answer the question directly.
- Cite the supplied source labels such as [S1] inline when using a fact.
- If sources conflict or do not answer the question, state that limitation.
- Do not infer current standings from old records.
"""
