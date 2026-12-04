from ai.agent import clean_user_facing_answer
from ai.prompts import AGENT_SYSTEM_INSTRUCTION, build_rag_prompt


def test_removes_single_and_range_source_markers():
    answer = "Antonelli won 9 races [S24]. The calendar had 23 rounds [S1-S23]."
    cleaned = clean_user_facing_answer(answer)
    assert "[S24]" not in cleaned
    assert "[S1-S23]" not in cleaned
    assert "Antonelli won 9 races." in cleaned
    assert "calendar had 23 rounds." in cleaned


def test_removes_sources_section_and_trailing_tool_shortcuts():
    answer = (
        "Mercedes finished first.\n\n"
        "#### **Sources (59)**\n- [S1] schedule\n- [S2] standings\n"
    )
    cleaned = clean_user_facing_answer(answer)
    assert cleaned == "Mercedes finished first."

    tool_footer = (
        "The 2026 calendar had 23 rounds.\n\n"
        "get race scheduleget driver standingsget constructor standingssearch f1 knowledge"
    )
    assert clean_user_facing_answer(tool_footer) == "The 2026 calendar had 23 rounds."


def test_removes_generic_source_disclaimer():
    answer = (
        "Mercedes scored the most points.\n"
        "Responses are generated using the project's indexed Formula 1 data.\n"
        "Verify important statistics against their original sources."
    )
    assert clean_user_facing_answer(answer) == "Mercedes scored the most points."


def test_prompt_requests_natural_chat_without_provenance_text():
    for phrase in ("source IDs", "Sources/References section", "tool names", "natural conversation"):
        assert phrase.lower() in AGENT_SYSTEM_INSTRUCTION.lower()

    rag_prompt = build_rag_prompt("Who leads?", ["Mercedes: 652 pts [S1]"])
    assert "Do not include source IDs" in rag_prompt
    assert "Cite supplied source labels" not in rag_prompt


def test_removes_comma_separated_citation_sets():
    cleaned = clean_user_facing_answer("The sprint venues included China and Miami [S2, S4, S5].")
    assert cleaned == "The sprint venues included China and Miami."
