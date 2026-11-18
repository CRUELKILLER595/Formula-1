from services.embedding_service import generate_embedding

from ai.chromadb_manager import (
    drivers_collection,
    teams_collection,
    circuits_collection,
    news_collection,
    schedule_collection
)


COLLECTIONS = {

    "drivers": drivers_collection,

    "teams": teams_collection,

    "circuits": circuits_collection,

    "news": news_collection,

    "schedule": schedule_collection

}


def semantic_search(
    collection_name: str,
    query: str,
    n_results: int = 5
):
    """
    Search a ChromaDB collection using semantic similarity.
    """

    if collection_name not in COLLECTIONS:

        raise ValueError(
            f"Unknown collection: {collection_name}"
        )

    collection = COLLECTIONS[collection_name]

    query_embedding = generate_embedding(query)

    results = collection.query(

        query_embeddings=[query_embedding],

        n_results=n_results,

        include=[
            "documents",
            "metadatas",
            "distances"
        ]

    )

    formatted_results = []

    documents = results.get("documents", [[]])[0]
    metadatas = results.get("metadatas", [[]])[0]
    distances = results.get("distances", [[]])[0]

    for document, metadata, distance in zip(
        documents,
        metadatas,
        distances
    ):

        formatted_results.append({

            "document": document,

            "metadata": metadata,

            "distance": distance

        })

    return formatted_results


def search_drivers(query, limit=5):

    return semantic_search(
        "drivers",
        query,
        limit
    )


def search_teams(query, limit=5):

    return semantic_search(
        "teams",
        query,
        limit
    )


def search_circuits(query, limit=5):

    return semantic_search(
        "circuits",
        query,
        limit
    )


def search_news(query, limit=5):

    return semantic_search(
        "news",
        query,
        limit
    )


def search_schedule(query, limit=5):

    return semantic_search(
        "schedule",
        query,
        limit
    )


def search_everything(query, limit=3):

    return {

        "drivers": search_drivers(query, limit),

        "teams": search_teams(query, limit),

        "circuits": search_circuits(query, limit),

        "news": search_news(query, limit),

        "schedule": search_schedule(query, limit)

    }


if __name__ == "__main__":
    print(drivers_collection.count())

    query = "Dutch Formula One World Champion"

    results = search_drivers(query)

    for result in results:

        print(result["metadata"])

        print(result["distance"])

        