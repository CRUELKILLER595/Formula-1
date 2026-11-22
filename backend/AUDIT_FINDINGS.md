# TrackSide Firestore audit findings — 22 November 2026

Project: `f1-info-87b20`  
Input: user-provided `trackside_data_audit.json` (read-only report)

## Field-quality issues

### Drivers
- `drivers/RUS.summary`: `George Russell may refer to:`
- `drivers/SAI.summary`: `Carlos Sainz may refer to:`

### Teams
- `teams/ALP.nationality`: missing (proposed: French)
- `teams/CAD.nationality`: missing (proposed: American)
- `teams/RBR.nationality`: missing (proposed: Austrian)
- `teams/VCARB.nationality`: missing (proposed: Italian)

### Circuits
- `circuits/montreal` and `circuits/villeneuve` both identify Circuit Gilles-Villeneuve.
- Proposed canonical record: `villeneuve`, because it already has the stable `circuit_id`, map coordinates and canonical asset path.
- Proposed alias: `montreal` -> `villeneuve`.
- Both Firestore documents are preserved; API list displays only the canonical entry and detail requests resolve the alias.

## News duplicate candidates

The audit reports 73 duplicate groups in total:

| Candidate class | Groups | Treatment |
|---|---:|---|
| Identical normalized URL | 32 | Safe to merge content and mark copies as aliases, after backup |
| Exact normalized headline + publication day | 5 | Syndicated candidates; collapse in list UI, preserve individual publisher URLs |
| Near-title similarity | 36 | Human review; do not auto-merge |

The 32 identical-URL groups contain 207 extra documents beyond one canonical document per group. The five exact-headline/day groups contain 84 extra records across their groups. These counts are not additive because candidate classes can overlap. A near-match is not automatically a duplicate. The repair script only marks exact canonical-URL duplicates. It leaves all records in Firestore and adds `duplicateOf` to the copies; API routes hide these from the list and resolve old article links to the canonical item.

## Additional field consistency findings (visible in the full document payloads)

The required-field auditor does not flag all malformed optional fields. The raw audit also showed:
- 20 driver documents have leading/trailing whitespace in `imageurl`.
- 23 circuit documents have malformed legacy lowercase `imageurl` values even though a valid `imageUrl` value is present; several circuit names/locations also have surrounding whitespace.
- `drivers/ALB.fastestLaps` contains a time string (`1:12.400`) rather than an obvious count; leave this for a schema decision rather than converting it automatically.
- `teams/HAA.currentDrivers` contains Bearman, Ocon, Hirakawa and Câmara. That combines full-time drivers with one-off/substitute appearances; model race substitutes/reserves separately rather than deleting those names without season-specific review.

The repair script adds `--normalize-media-fields` for the deterministic whitespace and legacy image URL mirror corrections. It deliberately does not reinterpret the fastest-lap field or rewrite the Haas lineup.

## Other collections

No required-field or duplicate candidates were reported for `schedule` (115 docs), `race_results` (193), `driver_standings` (114), `constructor_standings` (51) or `driver_elo` (46).

The dry-run historical standings backfill from the existing patch found 23 driver + 10 constructor records for 2020 and 21 driver + 10 constructor records for 2021. This is a separate apply operation, not part of this audit repair script.

## Safety policy of the included tool

- Dry-run by default.
- Explicit flags are required for writes.
- A JSON backup is written to `backend/exports/` before each write operation.
- No Firestore documents are deleted.
- ELO scores are not modified.
