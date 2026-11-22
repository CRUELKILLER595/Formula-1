"""Upload curated TrackSide driver/team gallery images to Firebase Storage.

Run from the backend directory after configuring FIREBASE_CREDENTIALS and
FIREBASE_STORAGE_BUCKET. This utility only writes when --apply is supplied.
"""
from __future__ import annotations

import argparse
import mimetypes
import os
import re
import uuid
from pathlib import Path
from urllib.parse import quote

import requests

BACKEND_DIR = Path(__file__).resolve().parents[1]
PROJECT_ROOT = BACKEND_DIR.parent
USER_AGENT = "TrackSideMediaSeeder/1.0 (F1 analytics project; contact project maintainer)"

LICENSES = {
    "CC BY-SA 4.0": "https://creativecommons.org/licenses/by-sa/4.0/",
    "CC BY 3.0": "https://creativecommons.org/licenses/by/3.0/",
    "AI-generated": None,
}

MEDIA_MANIFEST = [
    {
        "collection": "drivers",
        "display_name": "Yuki Tsunoda",
        "images": [
            {
                "filename": "Yuki_Tsunoda_Fullbody.png",
                "local_path": "frontend/src/assets/drivers/Yuki_Tsunoda_Fullbody.png",
                "caption": "Yuki Tsunoda · TrackSide full-body portrait",
                "attribution": "AI-generated for TrackSide",
                "license": "AI-generated",
            },
            {
                "filename": "Yuki_Tsunoda_RB21_Austria_2025.jpg",
                "url": "https://thumb.wikimedia.org/wikipedia/commons/thumb/b/b2/FIA_F1_Austria_2025_Nr._22_Tsunoda.jpg/1280px-FIA_F1_Austria_2025_Nr._22_Tsunoda.jpg",
                "caption": "Yuki Tsunoda driving the Red Bull RB21 · 2025 Austrian Grand Prix",
                "attribution": "Lukas Raich",
                "license": "CC BY-SA 4.0",
                "source_url": "https://commons.wikimedia.org/wiki/File:FIA_F1_Austria_2025_Nr._22_Tsunoda.jpg",
            },
            {
                "filename": "Yuki_Tsunoda_Interview_2025.png",
                "url": "https://upload.wikimedia.org/wikipedia/commons/thumb/5/54/Yuki_Tsunoda_2025.png/960px-Yuki_Tsunoda_2025.png",
                "caption": "Yuki Tsunoda · 2025 interview portrait",
                "attribution": "GOLDNRUSH PODCAST",
                "license": "CC BY 3.0",
                "source_url": "https://commons.wikimedia.org/wiki/File:Yuki_Tsunoda_2025.png",
            },
        ],
    },
    {
        "collection": "teams",
        "display_name": "Red Bull Racing",
        "images": [
            {
                "filename": "Red_Bull_F1_Car_2026.jpg",
                "url": "https://thumb.wikimedia.org/wikipedia/commons/thumb/2/2f/Red_Bull_F1_Car_%2855383927464%29.jpg/1280px-Red_Bull_F1_Car_%2855383927464%29.jpg",
                "caption": "Red Bull Formula One car · 2026 British Grand Prix",
                "attribution": "Jason Puddephatt",
                "license": "CC BY-SA 4.0",
                "source_url": "https://commons.wikimedia.org/wiki/File:Red_Bull_F1_Car_(55383927464).jpg",
            },
            {
                "filename": "Red_Bull_RB21_Austria_2025.jpg",
                "url": "https://thumb.wikimedia.org/wikipedia/commons/thumb/b/b2/FIA_F1_Austria_2025_Nr._22_Tsunoda.jpg/1280px-FIA_F1_Austria_2025_Nr._22_Tsunoda.jpg",
                "caption": "Red Bull RB21 at the 2025 Austrian Grand Prix",
                "attribution": "Lukas Raich",
                "license": "CC BY-SA 4.0",
                "source_url": "https://commons.wikimedia.org/wiki/File:FIA_F1_Austria_2025_Nr._22_Tsunoda.jpg",
            },
            {
                "filename": "Red_Bull_Zandvoort_2024.jpg",
                "url": "https://thumb.wikimedia.org/wikipedia/commons/thumb/7/7e/2024-08-24_Motorsport%2C_Formel_1%2C_Gro%C3%9Fer_Preis_der_Niederlande_2024_STP_3456_by_Stepro.jpg/1280px-2024-08-24_Motorsport%2C_Formel_1%2C_Gro%C3%9Fer_Preis_der_Niederlande_2024_STP_3456_by_Stepro.jpg",
                "caption": "Oracle Red Bull Racing at Zandvoort · 2024",
                "attribution": "Steffen Prößdorf",
                "license": "CC BY-SA 4.0",
                "source_url": "https://commons.wikimedia.org/wiki/File:2024-08-24_Motorsport,_Formel_1,_Gro%C3%9Fer_Preis_der_Niederlande_2024_STP_3456_by_Stepro.jpg",
            },
        ],
    },
]


def safe_filename(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", value).strip("._") or "image.bin"


def find_document(db, collection: str, display_name: str):
    wanted = re.sub(r"[^a-z0-9]+", "", display_name.lower())
    matches = []
    for doc in db.collection(collection).stream():
        data = doc.to_dict() or {}
        name = str(data.get("name") or data.get("Name") or "")
        candidate = re.sub(r"[^a-z0-9]+", "", name.lower())
        if candidate == wanted:
            matches.append(doc)
    if len(matches) > 1:
        raise RuntimeError(f"More than one {collection} document matches {display_name!r}.")
    return matches[0] if matches else None


def read_image(entry: dict) -> tuple[bytes, str]:
    if entry.get("local_path"):
        path = (PROJECT_ROOT / entry["local_path"]).resolve()
        if not path.is_file():
            raise FileNotFoundError(f"Missing local image: {path}")
        content = path.read_bytes()
        content_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        return content, content_type

    response = requests.get(
        entry["url"],
        headers={"User-Agent": USER_AGENT},
        timeout=(10, 40),
    )
    response.raise_for_status()
    content_type = response.headers.get("Content-Type", "image/jpeg").split(";", 1)[0]
    if not content_type.startswith("image/"):
        raise ValueError(f"Source did not return an image: {entry['url']}")
    return response.content, content_type


def upload_gallery_image(bucket, entity_path: str, entry: dict, apply: bool) -> dict:
    license_name = entry.get("license", "")
    if license_name not in LICENSES:
        raise ValueError(f"Unsupported/missing license for {entry.get('filename')}")

    filename = safe_filename(entry["filename"])
    blob_name = f"trackside-galleries/{entity_path}/{filename}"
    blob = bucket.blob(blob_name)
    token = str(uuid.uuid4())

    if not apply:
        return {
            "url": f"gs://{bucket.name}/{blob_name}",
            "caption": entry.get("caption", filename),
            "attribution": entry.get("attribution", ""),
            "sourceUrl": entry.get("source_url", ""),
            "license": license_name,
            "licenseUrl": LICENSES[license_name],
        }

    content, content_type = read_image(entry)
    blob.cache_control = "public, max-age=31536000"
    blob.upload_from_string(content, content_type=content_type)
    blob.metadata = {
        "firebaseStorageDownloadTokens": token,
        "license": license_name,
        "attribution": entry.get("attribution", ""),
        "sourceUrl": entry.get("source_url", ""),
    }
    blob.patch()

    download_url = (
        f"https://firebasestorage.googleapis.com/v0/b/{bucket.name}/o/"
        f"{quote(blob_name, safe='')}?alt=media&token={token}"
    )
    return {
        "url": download_url,
        "caption": entry.get("caption", filename),
        "attribution": entry.get("attribution", ""),
        "sourceUrl": entry.get("source_url", ""),
        "license": license_name,
        "licenseUrl": LICENSES[license_name],
    }


def main():
    parser = argparse.ArgumentParser(description="Seed TrackSide driver/team image galleries to Firebase Storage + Firestore.")
    parser.add_argument("--apply", action="store_true", help="Download, upload and merge galleryImages into Firestore.")
    args = parser.parse_args()

    if not args.apply:
        print("DRY RUN — no Firebase writes or image downloads. Use --apply to upload.")

    bucket_name = os.getenv("FIREBASE_STORAGE_BUCKET", "").strip()
    if not bucket_name:
        raise SystemExit("Set FIREBASE_STORAGE_BUCKET to your Firebase Storage bucket name before running this script.")

    from firebase_admin import storage
    from services.firestore_services import db

    bucket = storage.bucket(bucket_name=bucket_name)
    total = 0

    for entity in MEDIA_MANIFEST:
        doc = find_document(db, entity["collection"], entity["display_name"])
        if doc is None:
            print(f"[SKIP] Could not find {entity['collection']} record named {entity['display_name']!r}.")
            continue

        entity_path = f"{entity['collection']}/{doc.id}"
        gallery = [upload_gallery_image(bucket, entity_path, item, args.apply) for item in entity["images"]]
        print(f"[{ 'WRITE' if args.apply else 'PLAN' }] {entity_path}: {len(gallery)} images")
        if args.apply:
            doc.reference.set({"galleryImages": gallery}, merge=True)
            print("       Firestore galleryImages merged.")
        total += len(gallery)

    print(f"Finished. {total} gallery entries {'uploaded and saved' if args.apply else 'planned' }.")


if __name__ == "__main__":
    main()
