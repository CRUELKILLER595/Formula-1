# Patch notes — v3 discovery improvement

This revision addresses the zero-candidate discovery behaviour seen in the first Alexander Albon smoke test.

- Uses identity-first queries: full driver name and known aliases first, followed by short slot hints (`portrait`, `race`, `helmet`, `interview`, `garage`, `car`).
- Adds curated aliases for public naming variants including Alexander Albon / Alex Albon, Carlos Sainz Jr / Carlos Sainz, Andrea Kimi Antonelli, Nico Hülkenberg, Sergio Pérez, Kimi Räikkönen and Mika Häkkinen.
- Removes the unnecessary Openverse `size=large` query restriction; image candidates still need to meet the existing minimum pixel dimensions and licence/identity requirements.
- Commons downloads use the original file URL while the generated thumbnail URL is reserved for the review-page preview.
- `discovery_report.csv` now records queries tried plus raw and accepted result counts for Openverse and Commons. This differentiates empty searches from results rejected by the manager's filters.
- Preserves the no-Flickr-API policy and local exclusion of Flickr-indexed Openverse records.
- No TrackSide live images, source audit CSVs, or Firestore documents are modified by discovery.

Validation: 26 local unit tests passed. Live provider discovery still needs to be run from the user's C:\\F1 environment.
