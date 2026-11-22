"""Validated semantic search over the project's ChromaDB collections."""
from services.embedding_service import generate_embedding
from ai.chromadb_manager import (
    drivers_collection, teams_collection, circuits_collection,
    news_collection, schedule_collection, race_results_collection,
)

COLLECTIONS = {
    'drivers': drivers_collection,
    'teams': teams_collection,
    'circuits': circuits_collection,
    'news': news_collection,
    'schedule': schedule_collection,
    'race_results': race_results_collection,
}


def semantic_search(collection_name: str, query: str, n_results: int = 5):
    if collection_name not in COLLECTIONS:
        raise ValueError(f'Unknown collection: {collection_name}')
    query = str(query or '').strip()
    if not query:
        return []
    try:
        limit = max(1, min(int(n_results), 10))
    except (TypeError, ValueError):
        limit = 5

    collection = COLLECTIONS[collection_name]
    if collection.count() == 0:
        return []

    results = collection.query(
        query_embeddings=[generate_embedding(query)],
        n_results=min(limit, collection.count()),
        include=['documents', 'metadatas', 'distances'],
    )

    documents = (results.get('documents') or [[]])[0]
    metadatas = (results.get('metadatas') or [[]])[0]
    distances = (results.get('distances') or [[]])[0]
    ids = (results.get('ids') or [[]])[0]

    formatted = []
    for document_id, document, metadata, distance in zip(ids, documents, metadatas, distances):
        formatted.append({
            'id': document_id,
            'collection': collection_name,
            'document': document or '',
            'metadata': metadata or {},
            'distance': float(distance) if distance is not None else None,
        })
    return formatted


def search_drivers(query, limit=5): return semantic_search('drivers', query, limit)
def search_teams(query, limit=5): return semantic_search('teams', query, limit)
def search_circuits(query, limit=5): return semantic_search('circuits', query, limit)
def search_news(query, limit=5): return semantic_search('news', query, limit)
def search_schedule(query, limit=5): return semantic_search('schedule', query, limit)
def search_race_results(query, limit=5): return semantic_search('race_results', query, limit)


def search_everything(query, limit=3):
    return {name: semantic_search(name, query, limit) for name in COLLECTIONS}
