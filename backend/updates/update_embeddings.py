"""Incrementally upsert Firestore content into ChromaDB.

Unlike the earlier implementation, this never clears collections before
embedding. Existing records remain available if the embedding process fails.
Stale Chroma IDs are pruned only after all incoming documents were upserted.
"""
from services.firestore_services import db
from services.embedding_service import generate_embeddings
from ai.chromadb_manager import (
    drivers_collection, teams_collection, circuits_collection,
    news_collection, schedule_collection, race_results_collection,
)

BATCH_SIZE = 64


def scalar_metadata(data):
    clean = {}
    for key, value in (data or {}).items():
        if value is None:
            continue
        if isinstance(value, (str, int, float, bool)):
            clean[str(key)] = value
        elif hasattr(value, 'isoformat'):
            clean[str(key)] = value.isoformat()
    return clean


def driver_formatter(item):
    fields = ['name', 'nationality', 'team', 'championships', 'wins', 'podiums',
              'pole_positions', 'fastest_laps', 'elo', 'summary']
    return '\n'.join(f'{field}: {item.get(field, "")}' for field in fields)


def team_formatter(item):
    drivers = item.get('currentDrivers', [])
    if isinstance(drivers, list):
        drivers = ', '.join(map(str, drivers))
    return '\n'.join([
        f'Team: {item.get("name", "")}',
        f'Nationality: {item.get("nationality", "")}',
        f'Championships: {item.get("championships", "")}',
        f'Current drivers: {drivers}',
        f'Summary: {item.get("summary", "")}',
    ])


def circuit_formatter(item):
    fields = ['name', 'country', 'location', 'firstGrandPrix', 'length', 'laps', 'lapRecord', 'summary']
    return '\n'.join(f'{field}: {item.get(field, "")}' for field in fields)


def news_formatter(item):
    fields = ['title', 'description', 'content', 'source', 'published', 'url']
    return '\n'.join(f'{field}: {item.get(field, "")}' for field in fields)


def schedule_formatter(item):
    # These match the Firestore keys written by update_schedule.py.
    fields = ['grand_prix', 'official_name', 'country', 'location', 'race_date', 'round', 'event_format']
    return '\n'.join(f'{field}: {item.get(field, "")}' for field in fields)


def race_result_formatter(item):
    results = item.get('results') or []
    lines = [
        f'Race: {item.get("race_name", "")}',
        f'Season: {item.get("year", "")}',
        f'Round: {item.get("round", "")}',
        f'Circuit: {item.get("circuit_name", "")}',
        f'Country: {item.get("country", "")}',
        f'Date: {item.get("date", "")}',
        'Classification:',
    ]
    for row in results[:30]:
        lines.append(
            f'{row.get("position_text") or row.get("position")}: '
            f'{row.get("driver_name")} ({row.get("constructor_name")}) '
            f'— {row.get("points")} points; {row.get("status")}'
        )
    return '\n'.join(lines)


def index_collection(firestore_name, chroma_collection, formatter):
    print(f'Indexing {firestore_name}...')
    snapshots = list(db.collection(firestore_name).stream())
    documents = []
    for snapshot in snapshots:
        data = snapshot.to_dict() or {}
        text = formatter(data).strip()
        if not text:
            continue
        documents.append((snapshot.id, text, scalar_metadata(data)))

    desired_ids = {row[0] for row in documents}

    for start in range(0, len(documents), BATCH_SIZE):
        chunk = documents[start:start + BATCH_SIZE]
        texts = [row[1] for row in chunk]
        vectors = generate_embeddings(texts)
        chroma_collection.upsert(
            ids=[row[0] for row in chunk],
            documents=texts,
            embeddings=vectors,
            metadatas=[row[2] or {'source_collection': firestore_name} for row in chunk],
        )

    # Prune only after every upsert above succeeds.
    current = chroma_collection.get(include=[])
    stale = [item_id for item_id in current.get('ids', []) if item_id not in desired_ids]
    for start in range(0, len(stale), 400):
        chroma_collection.delete(ids=stale[start:start + 400])

    print(f'{firestore_name}: {len(documents)} indexed; {len(stale)} stale IDs pruned.')
    return len(documents)


def update_embeddings():
    jobs = [
        ('drivers', drivers_collection, driver_formatter),
        ('teams', teams_collection, team_formatter),
        ('circuits', circuits_collection, circuit_formatter),
        ('news', news_collection, news_formatter),
        ('schedule', schedule_collection, schedule_formatter),
        ('race_results', race_results_collection, race_result_formatter),
    ]
    totals = {}
    for firestore_name, chroma_collection, formatter in jobs:
        totals[firestore_name] = index_collection(firestore_name, chroma_collection, formatter)
    return totals


if __name__ == '__main__':
    update_embeddings()
