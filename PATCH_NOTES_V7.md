# Patch Notes — v7

- Added `discover --providers openverse commons` with selectable provider order.
- Added Commons-only mode so discovery can respect Openverse's reported 24-hour Retry-After cooldown without querying it again.
- Commons-only mode now fails early with a clear message when `--contact` / `TRACKSIDE_CONTACT` is missing.
- Discovery output now prints the selected provider sequence.
- Added tests proving Commons-only mode does not call Openverse.
- No changes to catalogue data, image files, audit CSVs, Firestore, driver statistics, `drivers.imageurl`, or ELO.
