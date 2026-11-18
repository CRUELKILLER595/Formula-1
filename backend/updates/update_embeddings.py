from services.firestore_services import db
from services.embedding_service import generate_embedding

from ai.chromadb_manager import (
    drivers_collection,
    teams_collection,
    circuits_collection,
    news_collection,
    schedule_collection
)
def clear_collection(collection):
    

    existing = collection.get()

    ids = existing.get("ids", [])

    if ids:
        collection.delete(ids=ids)
def index_collection(firestore_collection,
                     chroma_collection,
                     formatter):
    print(f"Indexing {firestore_collection}...")
    clear_collection(chroma_collection)
    docs=db.collection(firestore_collection).stream()
    for doc in docs:
        data=doc.to_dict()
        text=formatter(data)
        embedding=generate_embedding(text)
        metadata={}
        for key,value in data.items():
            if isinstance(
                value,
                (
                    int,
                    str,
                    bool,
                    float
                )
            ):
                metadata[key]=value
        chroma_collection.add(
        ids=[doc.id],
        documents=[text],
        embeddings=[embedding],
        metadatas=[metadata]

        )
    print(f"{firestore_collection}indexed")
def driver_formatter(driver):
    return f"""
Name:
{driver.get("name","")}

Nationality:
{driver.get("nationality","")}

Team:
{driver.get("team","")}

Championships:
{driver.get("championships","")}

Wins:
{driver.get("wins","")}

Podiums:
{driver.get("podiums","")}

Pole Positions:
{driver.get("pole_positions","")}

Fastest Laps:
{driver.get("fastest_laps","")}

Current ELO:
{driver.get("elo","")}

Summary:
{driver.get("summary","")}
"""
def team_formatter(team):

    current_drivers = ", ".join(
        team.get("currentDrivers", [])
    )

    return f"""
Team:
{team.get("name","")}

Nationality:
{team.get("nationality","")}

Championships:
{team.get("championships","")}

Current Drivers:
{current_drivers}

Summary:
{team.get("summary","")}
"""


def circuit_formatter(circuit):

    return f"""
Circuit:
{circuit.get("name","")}

Country:
{circuit.get("country","")}

Location:
{circuit.get("location","")}

First Grand Prix:
{circuit.get("firstGrandPrix","")}

Circuit Length:
{circuit.get("length","")}

Number Of Laps:
{circuit.get("laps","")}

Lap Record:
{circuit.get("lapRecord","")}

Summary:
{circuit.get("summary","")}
"""


def news_formatter(article):

    return f"""
Title:
{article.get("title","")}

Description:
{article.get("description","")}

Content:
{article.get("content","")}

Source:
{article.get("source","")}

Published:
{article.get("published","")}
"""


def schedule_formatter(race):

    return f"""
Grand Prix:
{race.get("event","")}

Official Name:
{race.get("official_name","")}

Country:
{race.get("country","")}

Location:
{race.get("location","")}

Date:
{race.get("date","")}

Round:
{race.get("round","")}

Winner:
{race.get("winner","")}
"""
def update_embeddings():

    index_collection(
        "drivers",
        drivers_collection,
        driver_formatter
    )

    index_collection(
        "teams",
        teams_collection,
        team_formatter
    )

    index_collection(
        "circuits",
        circuits_collection,
        circuit_formatter
    )

    index_collection(
        "news",
        news_collection,
        news_formatter
    )

    index_collection(
        "schedule",
        schedule_collection,
        schedule_formatter
    )
if __name__=="__main__":
    update_embeddings()


