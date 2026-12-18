import sys
import argparse
from pathlib import Path
from collections import Counter, defaultdict
import inspect

# Make the tools directory importable.
TOOLS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS_DIR))

import sync_driver_media_manifest as sync


IMAGE_FIELDS = [
    "url",
    "caption",
    "attribution",
    "sourceUrl",
    "license",
    "licenseUrl",
    "role",
    "order",
    "fileName",
    "mimeType",
    "commonsTitle",
    "provider",
]

DOCUMENT_FIELDS = [
    "driverName",
    "scope",
    "driverSlug",
    "imageHost",
    "schemaVersion",
]


def get_firestore_db():
    """Reuse the Firestore initialization from the sync script where possible."""

    # Look for common Firestore client factory names in the sync module.
    for name in (
        "get_firestore_client",
        "get_firestore_db",
        "get_db",
        "create_firestore_client",
    ):
        candidate = getattr(sync, name, None)

        if callable(candidate):
            try:
                signature = inspect.signature(candidate)
                required = [
                    p for p in signature.parameters.values()
                    if p.default is inspect.Parameter.empty
                    and p.kind in (
                        inspect.Parameter.POSITIONAL_ONLY,
                        inspect.Parameter.POSITIONAL_OR_KEYWORD,
                    )
                ]

                if not required:
                    return candidate()

            except (TypeError, ValueError):
                continue

    # Check for a Firestore client already created by the sync module.
    for name in ("db", "firestore_db", "client", "DB"):
        candidate = getattr(sync, name, None)

        if candidate is not None and hasattr(candidate, "collection"):
            return candidate

    # Fallback: use the Firebase Admin app initialized by importing sync.
    from firebase_admin import firestore
    return firestore.client()


def extract_documents(prepared):
    """Accept the normal dictionary return and common wrapped return formats."""

    if isinstance(prepared, dict):
        for key in ("documents", "payloads", "driver_documents"):
            value = prepared.get(key)
            if isinstance(value, dict):
                return value

        if all(isinstance(value, dict) for value in prepared.values()):
            return prepared

    if isinstance(prepared, (tuple, list)):
        for item in prepared:
            if isinstance(item, dict):
                for key in ("documents", "payloads", "driver_documents"):
                    value = item.get(key)
                    if isinstance(value, dict):
                        return value

                if all(isinstance(value, dict) for value in item.values()):
                    return item

    raise TypeError(
        "Could not identify the prepared Firestore documents returned "
        "by prepare_documents()."
    )


def image_map(document):
    """Map profile/gallery entries by their role."""

    result = {}

    profile = document.get("profileImage")
    if isinstance(profile, dict):
        result["profile"] = profile

    for image in document.get("galleryImages", []) or []:
        if not isinstance(image, dict):
            continue

        role = image.get("role")

        if not role and image.get("order") is not None:
            role = f"gallery-{image['order']}"

        if role:
            result[str(role)] = image

    return result


def short(value, limit=120):
    text = repr(value)
    return text if len(text) <= limit else text[:limit - 3] + "..."


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--details",
        action="store_true",
        help="Print individual field differences.",
    )
    args = parser.parse_args()

    print("========== FIRESTORE MEDIA COMPARISON ==========")

    # Build the proposed documents from the corrected manifest/report logic.
    prepared = sync.prepare_documents()
    expected_documents = extract_documents(prepared)

    db = get_firestore_db()

    collection_name = (
        getattr(sync, "COLLECTION_NAME", None)
        or getattr(sync, "COLLECTION", None)
        or "driver_media"
    )

    collection = db.collection(collection_name)

    documents_examined = 0
    documents_with_differences = 0
    total_differences = 0
    missing_documents = []
    differences_by_field = Counter()
    details = []
    missing_gallery_slots = defaultdict(list)
    extra_gallery_slots = defaultdict(list)

    for doc_id, expected_doc in sorted(expected_documents.items()):
        documents_examined += 1

        snapshot = collection.document(doc_id).get()

        if not snapshot.exists:
            missing_documents.append(doc_id)
            total_differences += 1
            differences_by_field["DOCUMENT MISSING"] += 1
            details.append((doc_id, "DOCUMENT MISSING", None, expected_doc))
            documents_with_differences += 1
            continue

        actual_doc = snapshot.to_dict() or {}
        document_diff_count = 0

        # Compare document-level fields.
        for field in DOCUMENT_FIELDS:
            if field not in expected_doc:
                continue

            expected_value = expected_doc.get(field)
            actual_value = actual_doc.get(field)

            if expected_value != actual_value:
                path = f"document.{field}"
                differences_by_field[path] += 1
                total_differences += 1
                document_diff_count += 1
                details.append(
                    (doc_id, path, actual_value, expected_value)
                )

        # Compare profile and gallery images by role.
        expected_images = image_map(expected_doc)
        actual_images = image_map(actual_doc)

        for role, expected_image in expected_images.items():
            if role not in actual_images:
                path = f"{role}.MISSING"
                differences_by_field[path] += 1
                total_differences += 1
                document_diff_count += 1

                if role.startswith("gallery-"):
                    missing_gallery_slots[doc_id].append(role)

                details.append((doc_id, path, None, expected_image))
                continue

            actual_image = actual_images[role]

            for field in IMAGE_FIELDS:
                if field not in expected_image:
                    continue

                expected_value = expected_image.get(field)
                actual_value = actual_image.get(field)

                if expected_value != actual_value:
                    path = f"{role}.{field}"
                    differences_by_field[path] += 1
                    total_differences += 1
                    document_diff_count += 1

                    details.append(
                        (doc_id, path, actual_value, expected_value)
                    )

        # Report any Firestore gallery roles not present in the manifest.
        for role in actual_images:
            if role not in expected_images and role.startswith("gallery-"):
                extra_gallery_slots[doc_id].append(role)

        if document_diff_count:
            documents_with_differences += 1

    print(f"\nDocuments examined: {documents_examined}")
    print(f"Documents with differences: {documents_with_differences}")
    print(f"Total field/structure differences: {total_differences}")
    print(f"Missing Firestore documents: {len(missing_documents)}")

    print("\n========== DIFFERENCES BY FIELD ==========")

    if differences_by_field:
        for field, count in differences_by_field.most_common():
            print(f"{field}: {count}")
    else:
        print("No differences found.")

    print("\n========== MISSING GALLERY SLOTS ==========")

    if missing_gallery_slots:
        for doc_id, slots in sorted(missing_gallery_slots.items()):
            print(f"{doc_id}: {', '.join(sorted(slots))}")
    else:
        print("No missing gallery slots.")

    print("\n========== EXTRA FIRESTORE GALLERY SLOTS ==========")

    if extra_gallery_slots:
        for doc_id, slots in sorted(extra_gallery_slots.items()):
            print(f"{doc_id}: {', '.join(sorted(slots))}")
    else:
        print("No extra gallery slots.")

    if missing_documents:
        print("\n========== MISSING FIRESTORE DOCUMENTS ==========")
        for doc_id in missing_documents:
            print(doc_id)

    if args.details:
        print("\n========== INDIVIDUAL FIELD DIFFERENCES ==========")

        for doc_id, path, actual, expected in details:
            print(f"\n{doc_id} | {path}")
            print(f"  FIRESTORE: {short(actual)}")
            print(f"  MANIFEST:  {short(expected)}")

    print("\n========== COMPARISON COMPLETE ==========")
    print("READ ONLY: Firestore was not modified.")
    print("IMAGE FILES: No image files were modified.")


if __name__ == "__main__":
    main()