# Formula-1 project completion runbook — Phases 3–5

## Apply order

1. Apply Phase 1 configuration fixes.
2. Apply Phase 2 data/API fixes.
3. Apply Phase 3 analytics files.
4. Apply Phase 4 AI/indexing/UI files.
5. Apply Phase 5 tests and run the checklist below.

## Phase 3 — race results and calculated ELO

From `backend/` with the virtual environment active:

```powershell
python -m updates.update_database --jobs race-results --start-year 2014 --end-year 2026
python -m updates.update_database --jobs elo --start-year 2014 --end-year 2026
```

The first run downloads completed race classifications from Jolpica-F1 and
caches JSON responses in `backend/.cache/jolpica/`. It writes normalized race
records to Firestore `race_results`. Re-running uses the local cache and skips
existing race documents unless `--refresh-cache` is supplied.

The ELO calculation starts at 1500 for each driver and uses pairwise race
finishing positions with K=24. This is a transparent project-defined metric,
not an official rating. It excludes rows without a numeric classified position.
It writes canonical ratings to `driver_elo` and updates existing `drivers`
profile documents when their document ID or code matches the result's driver
code. Drivers that cannot be matched are still available in `driver_elo`.

Register the optional analytics API blueprint in `backend/app.py`:

```python
from api.analytics import analytics_bp
```

Then add `analytics_bp` to the blueprint registration list. This exposes:

- `GET /api/analytics/elo`
- `GET /api/analytics/elo/<driver_id>`

The current Driver profile chart reads `elo_history` from the drivers document.
The patch replaces `Elochart.jsx` to fix its `XAxis dataKey` and empty history.

## Phase 4 — RAG assistant and safe embeddings

Add to `backend/.env`:

```env
GEMINI_API_KEY=your_key_here
GEMINI_MODEL=gemini-3.8-flash
EMBEDDING_MODEL=all-MiniLM-L6-v2
JOLPICA_BASE_URL=https://api.jolpi.ca/ergast/f1
```

The model is configurable. Confirm the model ID is enabled for your Gemini API
key before testing; change GEMINI_MODEL to another currently enabled model if needed. The backend uses the official `google-genai` SDK.

Rebuild/update Chroma indexes after the result ingestion:

```powershell
python -m updates.update_database --jobs embeddings
```

The replacement embedding updater uses Chroma `upsert`; it does not clear the
existing collection before embedding. It prunes stale IDs only after a full
collection upsert has completed. It adds a `race_results` collection and fixes
the schedule formatter to use `grand_prix` and `race_date`.

Start backend and frontend. Open `/assistant` and ask a question that is covered
by indexed data. The API endpoint is `POST /api/ai/chat` with JSON:

```json
{"query":"Compare the indexed career records for Lewis Hamilton and Max Verstappen","limit":4}
```

The answer includes retrieved source labels. This is a grounded prototype, not
live telemetry and not guaranteed to answer facts absent from Firestore/Chroma.

## Phase 5 — verification

From `backend/`:

```powershell
pip install -r requirements-dev.txt
python -m compileall -q .
python -m pytest -q
python app.py
```

From `frontend/` in another terminal:

```powershell
npm install
npm run lint
npm run build
npm run dev
```

Manually test:

- Home, Drivers, Driver detail/ELO chart, Teams, Team detail, Circuits,
  Circuit detail, Compare Drivers, Compare Constructors, Standings, Schedule,
  News, Article and Assistant pages.
- API routes: drivers, teams, circuits, standings, schedule, news, driver/team
  comparisons, `/api/ai/search`, and `/api/ai/chat`.
- Missing IDs return JSON 404; empty AI query returns JSON 400.
- Refresh once to verify Firestore and Chroma data persist.

## Time budget (10–12 focused hours, excluding sleep)

| Block | Task | Target |
|---|---|---:|
| 0 | Backup, git branch, apply Phase 1/2 | 45 min |
| 1 | Start backend/frontend, fix import/config/runtime errors | 90 min |
| 2 | Race results ingestion for 2018–2026 first; verify Firestore | 90 min |
| 3 | ELO calculation, profile mapping and chart validation | 75 min |
| 4 | Incremental embeddings rebuild; verify collection counts | 75 min |
| 5 | Gemini key/model test, RAG chat and Assistant UI | 90 min |
| 6 | API/UI regression, lint, build, tests | 90 min |
| 7 | Final cleanup, README, Git commit | 45 min |
| | Buffer | 60 min |

If time is tight, prioritize a stable app over historical coverage: use 2022–2026
for the first results ingestion, reduce the indexed news volume if needed, and
leave deployment automation for a later pass. Do not claim all historical data
is complete unless all requested seasons were ingested successfully.

## Data-safety rules

- Back up Firestore/export data before running bulk update jobs.
- Do not delete `backend/chroma_db` or `backend/.cache` during the session.
- Keep `.env` and Firebase service-account credentials out of Git.
- Never run ingestion or embeddings repeatedly in parallel.
- The API data provider is rate-limited; the Jolpica client caches responses
  and throttles requests.
