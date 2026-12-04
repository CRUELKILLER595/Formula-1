"""Shape Firestore profile documents for the TrackSide public profile APIs.

TrackSide no longer serves curated photo galleries. Keep singular profile images
(imageUrl/imageurl/logoUrl/carImageUrl) but suppress legacy gallery arrays and
related gallery metadata at the API boundary. Firestore records are not modified.
"""
from __future__ import annotations

from typing import Any

_GALLERY_KEYS = {
    "gallery",
    "galleryimages",
    "photogallery",
    "imagegallery",
    "mediagallery",
    "images",
    "galleryitems",
    "galleryphotos",
    "galleryurls",
}


def _is_gallery_key(key: Any) -> bool:
    normalized = "".join(character.lower() for character in str(key) if character.isalnum())
    return normalized in _GALLERY_KEYS


def without_gallery_fields(value: Any) -> Any:
    """Return a copy with gallery-only fields removed recursively.

    Does not mutate Firestore's dictionary and deliberately retains singular
    image fields such as imageUrl, imageurl, logoUrl and carImageUrl.
    """
    if isinstance(value, dict):
        return {
            key: without_gallery_fields(item)
            for key, item in value.items()
            if not _is_gallery_key(key)
        }
    if isinstance(value, list):
        return [without_gallery_fields(item) for item in value]
    if isinstance(value, tuple):
        return [without_gallery_fields(item) for item in value]
    return value
