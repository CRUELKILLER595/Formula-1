# Trackside — Historical Driver / Constructor Data Patch

This is a targeted overlay for the existing Trackside project (`C:\F1`). It is based on the supplied `F1-source.zip`, `TrackSide-Combined` frontend source, and the Firestore export for project `f1-info-87b20`.

## What the bug was

The current `drivers` documents contain a `team` field that represents the driver's current team. The leaderboard fetched the selected season's `driver_standings`, then loaded current driver profiles and used `drivers.team` to label historical standings. That made a driver such as Lewis Hamilton appear with his current Ferrari affiliation when viewing 2021, even though the 2021 race records identify Mercedes.

TrackSide already records the actual constructor on each race result in `race_results.results[]`. This patch treats those race-level records as the source of truth for historical affiliations.

## What this patch changes

### New Firestore derived collections

| Collection | Document ID | Purpose |
|---|---|---|
| `driver_team_history` | `2021_hamilton` | One document per driver per season, including constructor stints and the rounds each constructor was used |
| `constructor_season_history` | `2021_mercedes` | One document per constructor per season, including participating drivers and race-round coverage |

Both collections are derived from `race_results`. The migration does not rewrite `drivers`, `teams`, `race_results`, `driver_standings`, or `constructor_standings`.

A driver who used one constructor in a season has a simple `team` value. A mid-season switch is represented as a sequence such as `AlphaTauri → Red Bull`, plus detailed `team_history` stints with `from_round`, `to_round`, exact `rounds`, and `race_count`.

### Backend API

`backend/api/standings.py` now enriches each driver standing with the historical assignment for the requested year. It explicitly does **not** fall back to `drivers.team`. If the race result history is missing, the API returns no historical team rather than showing a possibly incorrect current team.

The endpoint URLs and their existing fields remain compatible:

- `GET /api/standings/drivers/<year>`
- `GET /api/standings/constructors/<year>`

The API reads the new derived collections when present. Before the backfill is run, it automatically derives the selected season directly from `race_results`, so the leaderboard can be corrected as soon as the backend and frontend overlay are deployed.

### Frontend leaderboard

`frontend/src/pages/Standings.jsx` no longer loads current driver profiles to infer each driver's team. It displays the backend's selected-season team value and shows a multi-team sequence for mid-season transfers. The existing layout, season selector, podiums, and endpoint paths are preserved.

## Files to overlay

Copy these files into the matching locations in `C:\F1`:

- `backend/api/standings.py` (replace existing file)
- `backend/services/historical_team_history.py` (new file)
- `backend/updates/backfill_historical_team_data.py` (new file)
- `backend/tests/test_historical_team_history.py` (new file)
- `frontend/src/pages/Standings.jsx` (replace existing file)

No `app.py`, `services/firestore_services.py`, `requirements.txt`, `api.js`, or CSS changes are required. The existing app already registers the standings blueprints, and the patch uses the current Firebase Admin SDK and frontend API helpers.

## Safe rollout

1. Commit or back up `C:\F1` first.
2. Overlay the five files above. Do not copy or replace any Firebase credential, `.env`, local database, or other project files.
3. From `C:\F1\backend`, run the unit tests:

   ```cmd
   ..\env\Scripts\python.exe -m pytest tests\test_historical_team_history.py
   ```

4. Preview from the existing Firestore export (offline; no Firebase writes):

   ```cmd
   ..\env\Scripts\python.exe updates\backfill_historical_team_data.py --input-json "C:\path\to\trackside_firestore_export.json" --start-year 2018 --end-year 2026
   ```

   Confirm that the output includes `CHECK 2021_hamilton: Mercedes` and `CHECK 2025_hamilton: Ferrari`.

5. Preview against the live Firestore database using the credentials already configured for Trackside:

   ```cmd
   ..\env\Scripts\python.exe updates\backfill_historical_team_data.py --start-year 2018 --end-year 2026
   ```

6. Only after reviewing the season coverage, write the two derived collections:

   ```cmd
   ..\env\Scripts\python.exe updates\backfill_historical_team_data.py --start-year 2018 --end-year 2026 --apply
   ```

   `--apply` is required to write. The script replaces only the deterministic documents it generates in `driver_team_history` and `constructor_season_history`; it never deletes documents and never modifies the source collections.

7. Restart the Flask backend and rebuild/restart the frontend:

   ```cmd
   cd /d C:\F1\frontend
   npm run build
   ```

## Verification checklist

- Select **2021** on `/standings`: Lewis Hamilton and Valtteri Bottas should show Mercedes; George Russell should show Williams.
- Select **2025**: Lewis Hamilton should show Ferrari.
- Select **2026**: affiliations should reflect the constructors recorded in 2026 race results.
- If a driver switches constructors mid-season, the team column should show the ordered sequence, and hovering the team label should show the stint round ranges.
- Constructor standings should remain season-specific and should include historical constructors already present in `constructor_standings`.
- Driver profiles may continue to show the driver's current team; the historical standings page no longer uses that current-profile field.

## Design notes

- The `teams` collection remains the current team-profile catalogue used by cards and profile pages. It is not used to reconstruct historical affiliations.
- `constructor_standings` remains the season-specific championship table. Historical teams are not removed merely because they no longer compete today.
- Constructor name / ownership lineage (for example, whether two differently named entries are considered one corporate lineage) is intentionally not inferred. That is a separate curated relationship; it must not rewrite official constructor IDs or historical championship results.
- The patch does not fetch new Formula 1 data. It uses the `race_results` records already maintained by Trackside.
