"""Persistent Chroma collections; paths do not depend on the launch directory."""
import os
from pathlib import Path

import chromadb
from chromadb.config import Settings

BACKEND_DIR = Path(__file__).resolve().parents[1]
CHROMA_PATH = Path(os.getenv('CHROMA_PERSIST_DIRECTORY', str(BACKEND_DIR / 'chroma_db'))).expanduser()
if not CHROMA_PATH.is_absolute():
    CHROMA_PATH = (BACKEND_DIR / CHROMA_PATH).resolve()

client = chromadb.PersistentClient(
    path=str(CHROMA_PATH),
    settings=Settings(anonymized_telemetry=False),
)


def createCollection(name: str):
    return client.get_or_create_collection(
        name=name,
        metadata={'hnsw:space': 'cosine'},
    )


drivers_collection = createCollection('drivers')
teams_collection = createCollection('teams')
circuits_collection = createCollection('circuits')
news_collection = createCollection('news')
schedule_collection = createCollection('schedule')
race_results_collection = createCollection('race_results')
