import os
from pathlib import Path

import firebase_admin
from firebase_admin import credentials, firestore
from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parents[1]
load_dotenv(BACKEND_DIR / ".env")


def initialize_firebase():
    # Reuse an existing Firebase application.
    if firebase_admin._apps:
        return firebase_admin.get_app()

    credentials_path = os.getenv(
        "FIREBASE_CREDENTIALS",
        "firebase_key.json"
    )

    path = Path(credentials_path).expanduser()

    if not path.is_absolute():
        path = (BACKEND_DIR / path).resolve()

    if path.is_file():
        cred = credentials.Certificate(str(path))
        return firebase_admin.initialize_app(cred)

    # Allows environments configured with Google ADC.
    try:
        return firebase_admin.initialize_app()
    except Exception as exc:
        raise RuntimeError(
            "Firebase credentials not configured. "
            "Set FIREBASE_CREDENTIALS in backend/.env "
            "or configure Application Default Credentials."
        ) from exc


firebase_app = initialize_firebase()
db = firestore.client(firebase_app)