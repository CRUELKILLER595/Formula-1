# v6 — Remaining 47-driver workflow

- Added `discover --exclude-driver-slugs` and `--include-driver-slugs` filters.
- Excluding `alexander-albon` now selects exactly 47 drivers: 23 current and 24 legacy (282 slots).
- The canonical 48-driver catalogue is retained and not modified by discovery filtering.
- Added `data/driver_image_manager/remaining_47_batch_plan.csv`, grouping the remaining drivers into 10 review/apply batches of up to five, with current and legacy kept separate.
- Improved apply summary so it reports complete sets against the staged driver sets rather than a misleading fixed `/48` denominator.
- Added unit tests for the 47-driver exclusion, composed scope/include/exclude filters, and invalid slugs.

This is an overlay update. It does not include or overwrite your main driver catalogue, existing images, manifests, reports, `.env` files, or Firestore documents.
