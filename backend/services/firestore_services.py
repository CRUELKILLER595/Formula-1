import os
from pathlib import Path
import json
import firebase_admin
from firebase_admin import credentials, firestore
from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parents[1]
load_dotenv(BACKEND_DIR / ".env")



def initialize_firebase():
    # Reuse an existing Firebase application.
    if firebase_admin._apps:
        return firebase_admin.get_app()

    configured = os.getenv("FIREBASE_CREDENTIALS", "").strip()

    if configured:
        path = Path(configured).expanduser()

        if not path.is_absolute():
            path = (BACKEND_DIR / path).resolve()

        if not path.is_file():
            raise FileNotFoundError(
                f"Firebase credentials file not found: {path}"
            )
    else:
        # Preserve support for the traditional local service-account file.
        default_path = (BACKEND_DIR / "firebase_key.json").resolve()
        path = default_path if default_path.is_file() else None

    if path is not None:
        with path.open("r", encoding="utf-8") as file:
            credential_info = json.load(file)

        if credential_info.get("type") == "service_account":
            # Render / service-account JSON
            cred = credentials.Certificate(str(path))
        else:
            # Local Google ADC, such as authorized_user credentials
            os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = str(path)
            cred = credentials.ApplicationDefault()
    else:
        # Fall back to the machine's configured Google ADC.
        cred = credentials.ApplicationDefault()

    project_id = (
        os.getenv("GOOGLE_CLOUD_PROJECT")
        or os.getenv("GCLOUD_PROJECT")
    )

    options = {"projectId": project_id} if project_id else None

    return firebase_admin.initialize_app(cred, options=options)


firebase_app = initialize_firebase()
db = firestore.client(firebase_app)
