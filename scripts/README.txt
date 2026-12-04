TrackSide Firestore JSON Export Tool — compatibility fix

This is a read-only recursive exporter. It reads all visible top-level collections
and recursively enumerates subcollections. It never writes or deletes Firestore data.

Install:
  python -m pip install firebase-admin

Set credentials in the SAME CMD window:
  set "GOOGLE_APPLICATION_CREDENTIALS=C:\Users\YOUR_WINDOWS_USER\AppData\Roaming\gcloud\application_default_credentials.json"
  set "GOOGLE_CLOUD_PROJECT=f1-info-87b20"

Run from C:\F1:
  C:\F1\.venv_import\Scripts\python.exe scripts\export_firestore_json.py --project-id f1-info-87b20 --output-dir exports

The script skips a small set of clearly named private/auth collections by default and
redacts fields whose names look credential-like. Before sharing the JSON, inspect it
for private data. Redaction is best-effort, not a guarantee.

This version fixes CollectionReference.path compatibility by constructing collection
paths from the recursive parent document path and collection ID.
