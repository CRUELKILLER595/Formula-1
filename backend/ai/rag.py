"""Retrieval-augmented answering over the local ChromaDB index."""
from ai.prompts import SYSTEM_INSTRUCTION, build_rag_prompt
from ai.llm import generate_text
from ai.retreiver import search_everything


def answer_question(question, limit=3):
    question = str(question or '').strip()
    if not question:
        raise ValueError('Question cannot be empty.')

    retrieved = search_everything(question, limit)
    context_blocks = []
    sources = []
    counter = 1

    for collection_name, rows in retrieved.items():
        for row in rows:
            metadata = row.get('metadata') or {}
            label = (
                metadata.get('name')
                or metadata.get('title')
                or metadata.get('grand_prix')
                or metadata.get('race_name')
                or metadata.get('driver_name')
                or row.get('collection')
            )
            source_id = f'S{counter}'
            context_blocks.append(
                f'[{source_id}] Collection: {collection_name}; Record: {label}\n'
                f'{row.get("document", "")}'
            )
            sources.append({
                'id': source_id,
                'collection': collection_name,
                'label': str(label),
                'metadata': metadata,
                'distance': row.get('distance'),
            })
            counter += 1

    if not context_blocks:
        return {
            'answer': 'I could not find relevant indexed Formula 1 data for that question. Try indexing the database or asking about a driver, team, circuit, race, schedule, or news article already in the project.',
            'sources': [],
        }

    prompt = build_rag_prompt(question, context_blocks)
    answer = generate_text(prompt, SYSTEM_INSTRUCTION)
    return {'answer': answer, 'sources': sources}
