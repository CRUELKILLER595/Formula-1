# TrackSide — Firestore repair tools + Docker Compose

Prepared for the `C:\F1` layout (`backend\` Flask API and `frontend\` React/Vite application).

This is an **overlay patch**, not a replacement repository. It does not contain your Firebase key, ADC credentials, local `.env` files, Firestore data, Chroma database or Node/Python virtual environments.

## 1. What the uploaded Firestore audit found

Audit input: `trackside_data_audit.json`, project `f1-info-87b20`.

| Collection | Documents | Audit findings |
|---|---:|---|
| `drivers` | 25 | 2 vague summaries: `RUS`, `SAI` |
| `teams` | 11 | 4 missing nationalities: `ALP`, `CAD`, `RBR`, `VCARB` |
| `circuits` | 29 | 1 duplicate-name pair: `montreal`, `villeneuve` |
| `news` | 260 | 73 duplicate candidate groups |
| `schedule` | 115 | No flagged issues |
| `race_results` | 193 | No flagged issues |
| `driver_standings` | 114 | No flagged issues in required fields |
| `constructor_standings` | 51 | No flagged issues in required fields |
| `driver_elo` | 46 | No flagged issues |

The 73 news groups break down into 32 identical-canonical-URL groups, 5 exact normalized headline/date groups, and 36 near-title-similarity pairs. These classes can overlap. The near-title groups are **review candidates**, not proof that the articles are duplicates. A row-by-row review file generated from your audit is included as `NEWS_DUPLICATE_REVIEW.csv`; it lists the candidate fingerprint, document IDs, titles, sources, URLs and publication dates.

### Repairs implemented by `backend/tools/apply_audit_repairs.py`

The script is dry-run by default and has four separately selectable write operations:

1. `--apply-profiles`
   - Adds missing nationalities: Alpine = French, Cadillac = American, Red Bull Racing = Austrian, Racing Bulls = Italian.
   - Replaces the placeholder biographies on `drivers/RUS` and `drivers/SAI`.
   - Fills the verified career totals shown on the official F1 driver profiles: George Russell (8 wins, 32 podiums, 13 poles, 0 titles) and Carlos Sainz (4 wins, 29 podiums, 6 poles, 0 titles).
   - Corrects Aston Martin's timeline fields: current Aston Martin identity = 2021; first entry of the current team lineage = 2018. The official team profile lists the first team entry as 2018.
   - Does not change TrackSide ELO values or driver/team relationships.

2. `--mark-exact-news-url-duplicates`
   - Merges the richest available fields into one canonical article for records sharing the same normalized URL.
   - Marks the other copies with `duplicateOf` and keeps the original Firestore documents. No deletes are performed.
   - The backup JSON is written before changes.
   - The API changes in this patch hide marked duplicate docs from `/api/news` and resolve old `/api/news/<duplicate-id>` links to the canonical article. The updated article detail page also adds a responsive reading layout with a properly sized hero image, readable metadata and source link.
   - Same-headline syndicated items with different URLs and near-title pairs are not changed in Firestore. The news API/UI already collapse exact same-day headline duplicates for presentation; the remaining near-title pairs require manual editorial review.

3. `--mark-circuit-alias`
   - Keeps `circuits/villeneuve` as the canonical Circuit Gilles-Villeneuve record.
   - Marks `circuits/montreal` as an alias of `villeneuve`, preserving the original document and old URLs.
   - The circuits API hides the alias from the directory and resolves `/api/circuits/montreal` to the canonical record.

4. `--normalize-media-fields`
   - Trims whitespace around driver `imageurl` values (20 affected driver records in the supplied audit).
   - Repairs malformed legacy circuit `imageurl` mirrors by copying the already-valid canonical `imageUrl` value (23 affected circuit records), and trims leading/trailing whitespace from circuit names/locations.
   - Keeps existing fields and documents; it writes a backup first.

Every write operation first saves a JSON backup in `backend/exports/`. No operation in this patch deletes a Firestore document.

> Important: the previous `apply_verified_profile_fixes.py` script proposed updating every team's driver lineup and included a fastest-lap value for Russell that is not listed in the official F1 career-stat block. Use the narrower `apply_audit_repairs.py` in this patch instead. It updates only the fields described above.

## 2. Apply the overlay to `C:\F1`

First make a Git commit or a separate copy of your repository.

1. Extract this ZIP into a temporary location, for example `C:\F1\TrackSide_Containerization_And_Audit_Patch`.
2. Open **CMD** and copy only the overlay files into the matching project folders:

```cmd
cd /d C:\F1

copy /Y TrackSide_Containerization_And_Audit_Patch\compose.yaml compose.yaml
copy /Y TrackSide_Containerization_And_Audit_Patch\.env.docker.example .env.docker.example

copy /Y TrackSide_Containerization_And_Audit_Patch\backend\Dockerfile backend\Dockerfile
copy /Y TrackSide_Containerization_And_Audit_Patch\backend\.dockerignore backend\.dockerignore
copy /Y TrackSide_Containerization_And_Audit_Patch\backend\tools\apply_audit_repairs.py backend\tools\apply_audit_repairs.py
copy /Y TrackSide_Containerization_And_Audit_Patch\backend\api\news.py backend\api\news.py
copy /Y TrackSide_Containerization_And_Audit_Patch\backend\api\article.py backend\api\article.py
copy /Y TrackSide_Containerization_And_Audit_Patch\backend\api\circuits.py backend\api\circuits.py
copy /Y TrackSide_Containerization_And_Audit_Patch\backend\api\circuit.py backend\api\circuit.py

copy /Y TrackSide_Containerization_And_Audit_Patch\frontend\Dockerfile frontend\Dockerfile
copy /Y TrackSide_Containerization_And_Audit_Patch\frontend\.dockerignore frontend\.dockerignore
copy /Y TrackSide_Containerization_And_Audit_Patch\frontend\nginx.conf frontend\nginx.conf
copy /Y TrackSide_Containerization_And_Audit_Patch\frontend\src\services\api.js frontend\src\services\api.js
copy /Y TrackSide_Containerization_And_Audit_Patch\frontend\src\pages\Assistant.jsx frontend\src\pages\Assistant.jsx
copy /Y TrackSide_Containerization_And_Audit_Patch\frontend\src\pages\Circuit.jsx frontend\src\pages\Circuit.jsx
copy /Y TrackSide_Containerization_And_Audit_Patch\frontend\src\pages\Article.jsx frontend\src\pages\Article.jsx
copy /Y TrackSide_Containerization_And_Audit_Patch\frontend\src\pages\Article.css frontend\src\pages\Article.css
```

These are targeted file copies. They do not wipe or mirror either project folder.

Append the contents of `GITIGNORE_DOCKER_SNIPPET.txt` to your existing root `.gitignore` (do not replace your existing `.gitignore`). This prevents `.env.docker`, the old Firebase key filename and Firestore repair backups from being committed.

## 3. Run the data repair tool first (outside Docker)

Use your already-working ADC credentials. From CMD:

```cmd
cd /d C:\F1\backend
set "PYTHONPATH=%CD%"
set "GOOGLE_CLOUD_PROJECT=f1-info-87b20"
set "FIREBASE_CREDENTIALS=%CD%\__adc_only__.json"
```

Preview all proposed changes:

```cmd
..\env\Scripts\python.exe tools\apply_audit_repairs.py
```

Apply only the profile field updates:

```cmd
..\env\Scripts\python.exe tools\apply_audit_repairs.py --apply-profiles
```

After reviewing the exact-URL duplicate groups, mark them as merged aliases (documents are retained):

```cmd
..\env\Scripts\python.exe tools\apply_audit_repairs.py --mark-exact-news-url-duplicates
```

After reviewing the circuit pair, mark Montreal as the alias of Villeneuve:

```cmd
..\env\Scripts\python.exe tools\apply_audit_repairs.py --mark-circuit-alias
```

Normalize the existing image path and circuit text inconsistencies:

```cmd
..\env\Scripts\python.exe tools\apply_audit_repairs.py --normalize-media-fields
```

Or apply all four operations together only after reviewing each section of the dry-run output:

```cmd
..\env\Scripts\python.exe tools\apply_audit_repairs.py --apply-profiles --mark-exact-news-url-duplicates --mark-circuit-alias --normalize-media-fields
```

Backups will appear in `backend\exports\firestore_backup_*.json`. Keep those files somewhere safe.

The existing 2020–2021 standings backfill remains a separate operation. Its dry run already returned 23 + 21 driver rows and 10 + 10 constructor rows. To apply it using the previously installed safe updater:

```cmd
..\env\Scripts\python.exe updates\update_standings.py --start-year 2020 --end-year 2021 --apply
```

## 4. Install Docker Desktop on Windows

1. Install Docker Desktop for Windows and enable the WSL 2 backend if prompted.
2. Start Docker Desktop and wait until the engine is running.
3. Open a **new CMD** window and verify:

```cmd
docker version
docker compose version
```

Official setup: https://docs.docker.com/desktop/setup/install/windows-install/

## 5. Configure local Docker authentication

The backend uses Firestore in your existing Firebase project. The Firestore database itself is a managed Google service; Docker only runs your API and frontend.

Copy the example environment file:

```cmd
cd /d C:\F1
copy .env.docker.example .env.docker
notepad .env.docker
```

Set `GOOGLE_CLOUD_ADC_PATH` to the ADC file you already created with:

```cmd
gcloud auth application-default login
```

The CMD output in your session showed this file:

```text
C:/Users/poona/AppData/Roaming/gcloud/application_default_credentials.json
```

If your Windows account changes, update the path. Do not copy this credential file into the repository or Docker image. Compose bind-mounts it read-only at `/run/secrets/google/application_default_credentials.json` inside the backend container. The container backend port 5000 is private to the Compose network; the browser only needs `http://localhost:8080`.

If AI chat should work in Docker, copy the value of your existing `GEMINI_API_KEY` from your private `backend/.env` into `.env.docker`. Do not commit `.env.docker`; it contains secrets.

## 6. Validate, build and start the containers

From `C:\F1`:

```cmd
docker compose --env-file .env.docker config
```

If the config is valid, build both images:

```cmd
docker compose --env-file .env.docker build
```

Start the services:

```cmd
docker compose --env-file .env.docker up -d
```

Inspect service state and logs:

```cmd
docker compose --env-file .env.docker ps
docker compose --env-file .env.docker logs -f backend
```

The services are:

- `backend`: Flask + Gunicorn on private container-network port 5000 (not published directly to Windows).
- `frontend`: production Vite build served by Nginx on port 80, mapped to `http://localhost:8080` by default.

Nginx forwards `/api/*` and `/static/*` to Flask. The frontend uses same-origin API paths in a production build; this avoids hard-coding `127.0.0.1` inside a container.

## 7. Verify TrackSide inside Docker

Open:

- http://localhost:8080 — TrackSide frontend
- http://localhost:8080/health — backend health forwarded through Nginx

You can also check API responses:

```cmd
curl.exe http://localhost:8080/api/drivers
curl.exe http://localhost:8080/api/teams
curl.exe http://localhost:8080/api/news
```

If the AI assistant uses the sentence-transformer model for the first time, the model is downloaded into the persistent `huggingface-cache` volume. The first AI request may take longer while it downloads and loads.

The Chroma persistent index is stored in the `chroma-data` volume. Model downloads and other runtime caches persist in named Docker volumes so they are not rebuilt every time you recreate a container.

## 8. Run the Firestore repair tools from inside Docker

Once the backend container is healthy, the same ADC mount is available to the tools:

```cmd
docker compose --env-file .env.docker exec backend python tools/apply_audit_repairs.py
```

Apply one or more reviewed operations by adding the flags shown in section 3. For example:

```cmd
docker compose --env-file .env.docker exec backend python tools/apply_audit_repairs.py --apply-profiles
```

For the standings backfill:

```cmd
docker compose --env-file .env.docker exec backend python updates/update_standings.py --start-year 2020 --end-year 2021
```

Add `--apply` only after reviewing the dry-run counts and samples.

## 9. Stop, restart and rebuild

Stop containers but retain Chroma and model caches:

```cmd
docker compose --env-file .env.docker down
```

Start again:

```cmd
docker compose --env-file .env.docker up -d
```

After code changes, rebuild and recreate the images:

```cmd
docker compose --env-file .env.docker up -d --build
```

**Do not use `docker compose down -v` for normal shutdown.** The `-v` flag removes named volumes, including the persisted Chroma index and model caches. Docker volumes are separate from the containers and survive ordinary container removal.

## 10. What gets containerized — and what does not

| Component | Where it runs |
|---|---|
| React/Vite built frontend | Nginx frontend container |
| Flask API and AI tools | Python/Gunicorn backend container |
| Chroma vector index | Persistent Docker named volume |
| Sentence-transformer model cache | Persistent Docker named volume |
| Firestore | Existing managed Firebase project `f1-info-87b20` |
| Gemini API | External API, key provided as runtime environment variable |
| Google authentication | Existing local ADC file mounted read-only |

This Compose setup is suitable for local development and a single-machine demonstration. For a public production server, use HTTPS, host-level firewall rules, managed secret storage, and a runtime service identity rather than exporting a developer's local ADC refresh-token file to a server. Never bake ADC credentials, Firebase keys, Gemini keys, or `.env` files into an image.

## 11. Troubleshooting

### `invalid mount config` or ADC path not found

Check `.env.docker` and make sure `GOOGLE_CLOUD_ADC_PATH` points to the actual file. Use forward slashes in the Windows path (`C:/Users/...`).

### `DefaultCredentialsError` / Firestore permission denied

The ADC file must be the one created by the Google account that can read/write project `f1-info-87b20`. Re-authenticate on the host if needed, then recreate the backend container:

```cmd
docker compose --env-file .env.docker up -d --force-recreate backend
```

### Gemini key missing

Check `GEMINI_API_KEY` in `.env.docker`, then recreate backend:

```cmd
docker compose --env-file .env.docker up -d --force-recreate backend
```

### Frontend page loads but API calls fail

Inspect both logs:

```cmd
docker compose --env-file .env.docker logs --tail=150 backend
docker compose --env-file .env.docker logs --tail=100 frontend
```

Make sure backend health is healthy and that the Nginx routes in `frontend/nginx.conf` proxy `/api/` and `/static/` to `backend:5000`.

### Container exits during AI model load

Give Docker Desktop more memory (4 GB minimum; 8 GB recommended for a smoother local experience), then restart. The CPU-only PyTorch install avoids bundling CUDA libraries; it still requires memory for the model and Chroma.
