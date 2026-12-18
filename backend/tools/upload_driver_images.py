"""Deprecated: TrackSide now stores Commons images as local frontend static assets.

Use `download_driver_images.py` instead. It downloads to frontend/public/driver-images
and optionally indexes the local URLs in Firestore. No Cloudinary account is needed.
"""
raise SystemExit(
    "This Cloudinary uploader is deprecated. Run backend/tools/download_driver_images.py instead."
)
