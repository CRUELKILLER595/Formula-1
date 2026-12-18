# Patch notes — v5 (alternate image URL fallback)

## Why this patch exists

The v4 staging log showed all six approved Alexander Albon candidates had their original image URL on `upload.wikimedia.org`. The first HTTP 429 paused that host for the run, and every selected row had no second approved candidate from a different host. The candidates did, however, include a Commons `Preview URL` on `thumb.wikimedia.org`, but v4 never attempted it.

## Changes

- Staging now tries each approved candidate's original `Image URL` first.
- If that URL fails, staging tries `Preview URL` when it is HTTPS and uses a different host.
- HTTP 429 pauses only the affected host for the current run. A different host is still eligible.
- If both original and preview URLs fail, staging proceeds to the next approved candidate.
- `stage_report.csv` now includes `Downloaded URL` and `Downloaded Host` so you can identify the actual URL/host that supplied the file.
- Original Commons `Source URL`, creator, and licence metadata remain unchanged for attribution.
- No new provider, Flickr API, API key, or paid service is added.
- Apply safeguards are unchanged: staging does not alter live images, audit CSVs, or Firestore.

## Verification

- 28 automated unit tests pass.
- Added a dedicated test that simulates `upload.wikimedia.org` returning HTTP 429 and `thumb.wikimedia.org` succeeding with a valid JPEG payload.
- Existing tests still cover the simulated failover between approved candidates on distinct hosts.

## Install

Extract this package into the TrackSide repository root (`C:\F1`) and overwrite the image-manager files. Keep the existing `approved_candidates.csv`; it does not need to be recreated.

Run:

```bash
./env/Scripts/python.exe -m unittest discover -s backend/tools/tests -v
./env/Scripts/python.exe backend/tools/multi_source_driver_image_manager.py stage --approved data/driver_image_manager/approved_candidates.csv
```

Inspect `data/driver_image_manager/stage_report.csv` and `staged_review.html`. Do not run `apply --apply` until all six staged images have been visually checked.
