# TrackSide — Isack Hadjar Gallery Repair

This is a targeted repair for **only** the `current-isack-hadjar` Firestore media gallery.

## What it changes

- Replaces the five Isack Hadjar gallery image files under `frontend/public/driver-images/current/isack-hadjar/`.
- Updates only `galleryImages` and `updatedAt` on `driver_media/current-isack-hadjar`.
- Refreshes the Isack Hadjar gallery rows in `data/driver_media_upload_manifest.csv` and `data/driver_image_download_report.csv` when those files exist.
- Creates a timestamped backup of the existing Firestore media document, Isack gallery files, and audit CSVs before overwriting.

## What it does not change

- It does **not** update `profileImage`. The current live API response showed a separate Melbourne Walk profile portrait, so this patch deliberately preserves it.
- It does not touch the Firestore `drivers` collection, `drivers.imageurl`, driver statistics, ELO history, routes, frontend components, or other drivers.
- It does not extract or replace the uploaded audit ZIP wholesale. Copy only this patch into the repository.

## Selected gallery set

| Slot | Photograph | Credit | Licence |
|---|---|---|---|
| gallery-1.png | Isack Hadjar in a December 2025 podcast interview | ZACK | CC BY 4.0 |
| gallery-2.jpg | 2024 Formula 2 feature race at Spa-Francorchamps | Joachim_Hofmann | CC BY-SA 2.0 |
| gallery-3.jpg | 2025 Emilia-Romagna GP weekend at Imola | Buczkowiak94 | CC BY 4.0 |
| gallery-4.jpg | 2025 Japanese GP, Free Practice 2 | Liauzh | CC BY-SA 4.0 |
| gallery-5.jpg | 2026 Bahrain GP race | Liauzh | CC BY-SA 4.0 |

All five entries have distinct source files and event contexts. The captions in the new Firestore metadata describe the actual files rather than inferred settings such as simulator training or studio photography.

## Installation (Git Bash)

From `/c/F1`, copy the patch ZIP contents into the repo root, preserving folders. Then run:

```bash
./env/Scripts/python.exe backend/tools/apply_isack_hadjar_gallery_patch.py --dry-run
```

Review the source/credit/licence list printed by the dry run. Then apply:

```bash
./env/Scripts/python.exe backend/tools/apply_isack_hadjar_gallery_patch.py --apply --delay 2.0
```

The script imports the existing Firestore `db` from `backend/app.py`, downloads the five Commons files with retry/backoff, checks their image signatures, creates a backup under `data/driver_image_repair_backups/`, and partially updates the Firestore document. If the Firestore update fails after installation, overwritten image files are restored from the backup.

After the script succeeds, rebuild the static frontend image so Nginx serves the new files:

```bash
docker compose --env-file .env up -d --build backend frontend
```

Verify the returned URLs and captions:

```bash
curl.exe -s http://localhost:8080/api/driver-media/current/isack-hadjar
```

Then verify all five image URLs with:

```bash
for path in \
  /driver-images/current/isack-hadjar/gallery-1.png \
  /driver-images/current/isack-hadjar/gallery-2.jpg \
  /driver-images/current/isack-hadjar/gallery-3.jpg \
  /driver-images/current/isack-hadjar/gallery-4.jpg \
  /driver-images/current/isack-hadjar/gallery-5.jpg
do
  printf '%s: ' "$path"
  curl.exe -s -o /dev/null -w '%{http_code} | %{content_type} | %{size_download} bytes\n' \
    "http://localhost:8080$path"
done
```

Expected: HTTP `200` for every file, with `image/png` for gallery-1 and `image/jpeg` for gallery-2 through gallery-5. Hard-refresh the Isack Hadjar profile with `Ctrl+Shift+R`.

## Source and licence pages

- [Isack Hadjar 2025.png — interview screenshot, ZACK, CC BY 4.0](https://commons.wikimedia.org/wiki/File:Isack_Hadjar_2025.png)
- [2024 Spa F2 race — Joachim_Hofmann, CC BY-SA 2.0](https://commons.wikimedia.org/wiki/File:2024-07-28_051_Spa,_Formel_2_Hauptrennen;_Isack_Hadjar_(53891284549).jpg)
- [2025 Imola GP — Buczkowiak94, CC BY 4.0](https://commons.wikimedia.org/wiki/File:2025_ImolaGP_Isack_Hadjar.jpg)
- [2025 Japan GP FP2 — Liauzh, CC BY-SA 4.0](https://commons.wikimedia.org/wiki/File:2025_Japan_GP_-_Racing_Bulls_-_Isack_Hadjar_-_FP2.jpg)
- [2026 Bahrain GP — Liauzh, CC BY-SA 4.0](https://commons.wikimedia.org/wiki/File:2026_Bahrain_GP_-_Red_Bull_-_Isack_Hadjar_-_Race.jpg)

The script stores author, licence, licence URL, Commons title and source page in each gallery record.
