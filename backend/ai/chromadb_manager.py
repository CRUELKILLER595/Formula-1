import chromadb
from chromadb.config import Settings
client=chromadb.PersistentClient(
    path="./chroma_db",
    settings=Settings(anomylized_telemetry=False)
)
def createCollection(name:str):
    return client.get_or_create_collection(
        name=name,
        metadata={
            "hnsw:space":"cosine"
        }

    )
drivers_collection = createCollection("drivers") 
teams_collection =createCollection("teams")
circuits_collection=createCollection("circuits")
news_collection=createCollection("news")
schedule_collection=createCollection("schedule")