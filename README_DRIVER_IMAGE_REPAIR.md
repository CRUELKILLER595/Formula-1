# TrackSide Driver Image Audit + Repair Pack (v3)

This pack was prepared from the uploaded `trackside_driver_media_audit.zip` (288 manifest slots and 291 local image files). It contains the visual audit, eight contact sheets, a reviewed replacement plan, and a local repair script.

## What the audit found

- The main issue is not only framing. Some files are cars, event signage, logos, empty venues, duplicate crops, or photographs of a different driver.
- The audit is conservative: driver-specific race-car photographs remain marked for review/context rather than being treated as automatically wrong. A car image can be relevant to a driver, but is not always suitable for a profile portrait.
- The plan contains **19 exact Wikimedia Commons replacements**, **10 same-driver profile/gallery swaps** (20 slots corrected without downloading a second copy), **21 gallery entries to stop displaying**, and **4 manual-review items**.
- Images removed from the gallery are not deleted from disk. They remain available for rollback and inspection.

Open `reports/driver_image_audit.csv` for all 288 slot decisions. Open `reports/contact_sheets/` to visually inspect the original image set in groups of six slots per driver.

## Apply the repair to your existing C:\F1 repository

Extract this ZIP somewhere inside `C:\F1`. The commands below assume the extracted folder is named `TrackSide_Driver_Image_Audit_Pack` and you are using Git Bash.

```bash
cd /c/F1

mkdir -p backend/tools data reports
cp -f TrackSide_Driver_Image_Audit_Pack/backend/tools/repair_driver_image_library.py backend/tools/repair_driver_image_library.py
cp -f TrackSide_Driver_Image_Audit_Pack/data/driver_image_replacements.json data/driver_image_replacements.json
cp -f TrackSide_Driver_Image_Audit_Pack/reports/driver_image_audit.csv reports/driver_image_audit.csv
```

Do **not** overwrite your live `data/driver_image_download_report.csv` or `data/driver_media_upload_manifest.csv` with the `.original.csv` snapshots included in this pack. The repair script expects those live files already present in your repository, as they were in the uploaded audit bundle.

## Step 1 — dry run (recommended)

Run from the repository root:

```bash
./env/Scripts/python.exe backend/tools/repair_driver_image_library.py --dry-run
```

If your Python environment is not at `./env/Scripts/python.exe`, use the same Python interpreter/environment that runs your backend and has `requests`, `python-dotenv`, and the Firebase Admin dependencies installed.

The dry run:

- Queries the exact Commons file pages in the plan.
- Checks that the page resolves to an image.
- Checks the author/attribution and licence metadata.
- Checks the driver identity terms in the title/description/categories.
- Checks that the image is at least 300 pixels on its shorter side.
- Prints the exact file title, author, licence, and source dimensions.
- Continues after a candidate fails validation, marks it as skipped, and retains the existing image. It does not weaken identity, licence, resolution, or attribution checks.

It does not download image bytes, change any local files, write CSVs, or contact Firestore.

Review the output. Failed candidates are skipped rather than aborting the entire dry run. The Jim Clark portrait and Oscar Piastri profile use reviewed author credits from their Commons file pages because their machine-readable author fields are missing or incomplete. Other candidates that fail remain unchanged. Do not weaken the identity or licence checks; replace a failed file title with a better-reviewed Commons file or leave the existing image in place.

## Step 2 — apply

After reviewing the validation output, run apply. Any failed candidate is skipped and its original image is retained; the remaining valid repairs can proceed:

```bash
./env/Scripts/python.exe backend/tools/repair_driver_image_library.py --apply
```

The script downloads Commons thumbnails at up to 1800 pixels wide, then:

1. Backs up every touched image and CSV under `data/driver_image_repair_backups/<timestamp>/`.
2. Replaces only the Commons image slots that passed metadata and download validation. A skipped candidate retains its original file and is marked in the report.
3. Swaps the 10 same-driver profile/gallery pairs, preserving each target slot's URL, filename, role, and ordering.
4. Removes the 21 confirmed wrong/duplicate gallery entries from the relevant Firestore `driver_media` arrays. The physical files are retained.
5. Updates `data/driver_image_download_report.csv`, `data/driver_media_upload_manifest.csv`, and `reports/driver_image_audit.csv`.
6. Updates only the affected `driver_media` Firestore documents in one batch.

The script never writes to the `drivers` collection and never modifies driver points, career statistics, ELO values, or `elo_history`.

`--skip-firestore` exists only for a deliberate local-only repair. Avoid it for the normal workflow because the Firestore media response also contains attribution and gallery metadata that should match the changed local files.

## Step 3 — rebuild the frontend

The image files are in Vite's `public` directory, which is copied into the Nginx image at build time. After a successful apply:

```bash
docker compose --env-file .env build frontend
docker compose --env-file .env up -d --no-deps --force-recreate frontend
```

Hard-refresh the browser (`Ctrl + Shift + R`) and inspect the Current and Legacy profile galleries.

## Important scope limitation: current profile hero images

The uploaded audit ZIP did **not** contain the files referenced by the main Firestore `drivers.imageurl` values such as `/static/images/drivers/Albon.png`, nor the actual `/static/images/drivers/` assets. This pack therefore repairs the audited `frontend/public/driver-images/` library and the separate Firestore `driver_media` collection only.

Your Current Drivers cards/profile hero may still prefer `drivers.imageurl` from the main `drivers` collection. This script intentionally does not modify those paths or that collection. To audit/replace those main hero assets too, a separate archive of `backend/static/images/drivers/` (or the exact folder containing those `imageurl` targets) is required.

## Manual-review items deliberately left unchanged

- Ryo Hirakawa profile: the existing portrait-like frame contains a car; the only face image in the pack is partly obscured.
- Oliver Bearman profile: the existing profile is a car; the possible walk image is not sufficiently clear to move automatically.
- Nelson Piquet profile: no verified, sufficiently clear, broadly reusable portrait was selected; avoid substituting Nelson Angelo Piquet (his son) or a source with a known copyright-jurisdiction warning.
- Carlos Reutemann profile: no safe portrait was selected. Some Commons portrait scans are described as public domain in Argentina but also carry a warning about restored US copyright.

These rows are marked `MANUAL REVIEW REQUIRED` in the audit CSV.

## Backups and rollback

Every run with `--apply` makes a timestamped backup before mutation. To roll back, copy the corresponding files from the latest `data/driver_image_repair_backups/<timestamp>/` folder back to their original relative paths. The folder includes `BACKUP_MANIFEST.json` to identify the copied files and `FIRESTORE_BEFORE.json` to preserve the affected Firestore document values before repair. The Firestore JSON snapshot is a recovery reference; restore it manually through an approved Firestore admin workflow if you ever need to roll the database back.

The repair only updates image files, image report/manifest CSVs, and the separate `driver_media` metadata documents. It does not change React page architecture or any backend route.

## Patch v4 — Firestore client scope fix

If you previously ran v3 and received `NameError: name 'db' is not defined`, use the v4 script. The Firestore client is now passed explicitly to `firestore_updates_from_plan(...)`; its document preparation path has been mock-tested.

From Git Bash at `/c/F1`, after extracting v4 into the repository root:

```bash
cp -f TrackSide_Driver_Image_Audit_Pack/backend/tools/repair_driver_image_library.py backend/tools/repair_driver_image_library.py
cp -f TrackSide_Driver_Image_Audit_Pack/data/driver_image_replacements.json data/driver_image_replacements.json
./env/Scripts/python.exe backend/tools/repair_driver_image_library.py --apply --delay 2.0
```

The v3 NameError happened before the script's local-file/CSV write block and before the Firestore batch commit. It created a timestamped backup folder, but did not apply replacements, swaps, CSV changes, or Firestore changes.
