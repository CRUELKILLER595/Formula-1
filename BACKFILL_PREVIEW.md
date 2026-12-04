# Backfill preview against the supplied Trackside export

**Input export:** `trackside_firestore_export.json` (uploaded 22 November 2026)
**Firestore project:** `f1-info-87b20`
**Mode:** read-only; no Firestore writes were performed

## Derived records

- Race-result documents read: **193**
- Driver-season history documents generated: **198**
- Constructor-season history documents generated: **91**
- Coverage: **2018–2026**

| Season | Driver-season records | Constructor-season records |
|---:|---:|---:|
| 2018 | 20 | 10 |
| 2019 | 20 | 10 |
| 2020 | 23 | 10 |
| 2021 | 21 | 10 |
| 2022 | 22 | 10 |
| 2023 | 22 | 10 |
| 2024 | 24 | 10 |
| 2025 | 21 | 10 |
| 2026 | 25 | 11 |

## Standings join validation

The derived result history matched every driver and constructor entry in the supplied `driver_standings` and `constructor_standings` collections for all seasons **2020–2026**. No unmatched standing rows were found in that export snapshot.

| Check | Derived season team |
|---|---|
| Lewis Hamilton — 2021 | Mercedes |
| Lewis Hamilton — 2025 | Ferrari |

This validates the season joins using the export snapshot. The live migration script reads the current Firestore `race_results` collection when run without `--input-json`, so its preview may include later races or corrections added after this export.
