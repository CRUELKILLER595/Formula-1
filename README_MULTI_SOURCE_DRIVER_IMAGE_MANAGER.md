# TrackSide Multi-Source Driver Image Manager

This package extends the TrackSide image workflow from a Wikimedia-only downloader to a provider-fallback system for **all 48 drivers** in the supplied media audit: **24 current + 24 legacy**, six slots each (**288 image slots**).

It does not contain a pre-downloaded set of 288 photos. Instead, it searches image APIs when run locally, builds a visual candidate review page, stages only approved images, and then safely updates TrackSide's existing local media library and `driver_media` Firestore documents.

## What it does

- Searches **Openverse** first, using its public API and an explicit CC BY / CC BY-SA / CC0 / Public Domain Mark allowlist. Wikimedia- and Flickr-derived results are filtered locally from Openverse metadata and URLs, so no guessed Openverse source slug can cause HTTP 400.
- Uses **Wikimedia Commons** as a separate direct fallback when `TRACKSIDE_CONTACT` is configured. Direct Wikimedia Commons candidates are eligible for approval and staging; they are not treated as Flickr or as a removed provider.
- Records the actual source provider, direct image host, source page, creator/attribution, licence, licence URL, dimensions where supplied, title, query and candidate score.
- Searches identity-first rather than using the old long 7–10 word slot phrases. For each slot it tries the full driver name (and known public-name aliases), then a short slot hint such as `portrait`, `race`, `helmet`, `interview`, `garage` or `car`. This avoids over-constraining both Openverse full-text search and Wikimedia Commons search.
- Checks that source metadata refers to the driver before a candidate is included. It recognises curated aliases such as Alexander Albon / Alex Albon and common accented spellings, accepts carefully selected distinctive surnames with F1 context, and still rejects ambiguous surnames such as “Hill” without stronger identity evidence.
- Prefers candidates from different image hosts. During download, a host that returns **HTTP 429** is paused for the remainder of that run; the downloader tries the next approved candidate from another host instead of repeatedly retrying the blocked one.
- Detects duplicate candidate URLs and duplicate downloaded bytes within each driver's six slots.
- Requires visual approval before download and another visual review before the live library is changed.
- Creates backups and updates only the matching `driver_media` documents. Incomplete driver sets are held back by default.

## Scope and safeguards

**Updated on apply:**

- `frontend/public/driver-images/{current|legacy}/{slug}/...`
- `data/driver_image_download_report.csv`
- `data/driver_media_upload_manifest.csv`
- `driver_media/{scope}-{slug}` fields `profileImage`, `galleryImages`, and the normal media-document metadata.

**Not modified:**

- The `drivers` Firestore collection and every `drivers.imageurl` field.
- Driver statistics, standings, historical statistics or ELO values/history.
- React components, frontend routes, backend API routes or other driver documents.
- Existing media for a driver whose full six-slot set is not staged.

The current driver profile UI may continue to prefer `drivers.imageurl` as its portrait source. This package deliberately leaves that field alone; it updates the audited `driver_media` media library, which also serves legacy media and galleries.

## 1. Install

Extract the package into the root of `C:\F1`, keeping the directory structure. The final paths should include:

```text
C:\F1\backend\tools\multi_source_driver_image_manager.py
C:\F1\data\driver_image_manager\driver_catalog.json
C:\F1\requirements-image-manager.txt
```

From Git Bash:

```bash
cd /c/F1
./env/Scripts/python.exe -m pip install -r requirements-image-manager.txt
```

The script uses your existing TrackSide `backend/.env` / root `.env` for Firestore configuration only when applying changes. It does not modify either environment file.

## 2. Configure providers

### Openverse

Openverse supports anonymous API requests; an access token is optional. Set `OPENVERSE_ACCESS_TOKEN` only if you have registered an API application and obtained a token. Do not put credentials in the source code or commit them.

### Wikimedia Commons

Commons requests use a descriptive TrackSide User-Agent. Set a real project contact URL or email before discovery:

```bash
export TRACKSIDE_CONTACT="https://github.com/YOUR_ACCOUNT/YOUR_TRACKSIDE_REPO/issues"
```

Replace the example with an actual public contact page or a mailto address you control. If it is not configured, the tool skips direct Commons API requests rather than sending an anonymous, unidentifiable bot request.

Openverse's source index can include many providers. This tool filters out results identified as Wikimedia- or Flickr-derived, including image URLs on those services, before the direct Wikimedia Commons adapter runs as the final fallback. The manager deliberately does not send a guessed `excluded_source` slug: Openverse validates that parameter against its live `/v1/images/stats/` source names, so an unverified slug can cause every request to fail with HTTP 400. Filtering is performed against each Openverse result's provider, source and URLs instead. Importantly, the staging validator removes Flickr rows only; direct Wikimedia Commons rows are allowed because Commons is still an enabled provider.

## 3. Discover candidates for the remaining 47 drivers

### Provider selection and rate-limit handling

The default provider order is `openverse commons`. If a provider returns HTTP 429 with a long `Retry-After`, do not keep querying it during that cooldown. Select only the provider that is currently available. v7 adds `--providers` for this purpose:

- `--providers commons` searches Wikimedia Commons only (requires a real `--contact` value).
- `--providers openverse` searches Openverse only.
- `--providers openverse commons` searches both in that order (the default).

When Openverse is cooling down, use `--providers commons` and `--minimum-hosts 1`; later, after its Retry-After period, return to both providers to increase independent-host diversity.


Alexander Albon has already been applied and is intentionally excluded from the next discovery run. The canonical catalogue remains 48 drivers (24 current, 24 legacy); discovery filtering does not delete or rewrite the catalogue. The remaining set is 23 current + 24 legacy = 47 drivers / 282 image slots.

Set a real project contact for Commons requests. Use a public project issue page or an email address you control. Do not leave the placeholder text in the command:

```bash
export TRACKSIDE_CONTACT="https://github.com/YOUR_ACCOUNT/YOUR_TRACKSIDE_REPO/issues"
```

Run discovery once for all 47 remaining drivers:

```bash
./env/Scripts/python.exe backend/tools/multi_source_driver_image_manager.py discover \
  --scope all \
  --providers openverse commons \
  --exclude-driver-slugs alexander-albon \
  --candidates-per-slot 4 \
  --per-provider 8 \
  --minimum-hosts 2 \
  --delay 1.2 \
  --contact "YOUR_REAL_PROJECT_CONTACT_URL"
```

The command should report: `Eligible drivers: 47 / 48 catalogued.` It generates candidates and a review page; it does not download or apply images. Outputs are:

```text
data/driver_image_manager/candidates.csv
data/driver_image_manager/discovery_report.csv
data/driver_image_manager/review_candidates.html
data/driver_image_manager/remaining_47_batch_plan.csv
```

The batch plan separates current and legacy drivers into groups of up to five. It is a review/apply plan, not a separate API discovery run. Use the same discovery results for all batches; do not rerun discovery between batches because that overwrites the current candidates and review page.

Open the review page:

```bash
explorer.exe data/driver_image_manager/review_candidates.html
```

### Review and approve one batch at a time

Use `remaining_47_batch_plan.csv` to identify the drivers in the next batch (CUR-01, CUR-02, etc., then LEG-01, LEG-02, etc.). In the browser review page:

1. Filter by a driver's name, approve the acceptable candidates for all six slots, then filter for the next driver in the same batch.
2. Keep selections checked while changing the filter. Approve more than one candidate per slot when possible so staging has alternatives. Prefer candidates from different image hosts; for Commons candidates, v5 can try the `thumb.wikimedia.org` preview host when `upload.wikimedia.org` returns 429.
3. When all drivers in that batch have been reviewed, export `approved_candidates.csv`. Only the checked rows are marked `YES`; other drivers/rows remain `NO`.
4. Copy the downloaded file into `data/driver_image_manager/approved_batch_01.csv` (change the batch number for each group).

Example batch file copy from Git Bash:

```bash
cp ~/Downloads/approved_candidates.csv data/driver_image_manager/approved_batch_01.csv
```

Keep each batch approval CSV as a record. Do not include Alexander Albon in any new batch. If a slot has no suitable candidates, leave it unapproved; do not approve a wrong or unrelated image just to complete the set.


## 4. Stage approved images (no live changes)

```bash
./env/Scripts/python.exe backend/tools/multi_source_driver_image_manager.py stage --approved data/driver_image_manager/approved_batch_01.csv
```

For the next group, use `approved_batch_02.csv`, and so on.

The downloader:

1. Tries the approved candidates in rank order.
2. Validates the response MIME type, file signature and file size.
3. On HTTP 429, records `Retry-After`, pauses that host for the rest of the current run, and tries another approved candidate from a different host.
4. Rejects duplicate image bytes already used for another slot of the same driver.
5. Writes successful downloads only under `data/driver_image_manager/staging/`.

It creates:

```text
data/driver_image_manager/stage_report.csv
data/driver_image_manager/staged_review.html
```

Open the staged review:

```bash
explorer.exe data/driver_image_manager/staged_review.html
```

Visually check the photographs and titles. The tool cannot reliably infer image contents from metadata alone; human review is intentionally part of the workflow.

## 5. Dry-run, then apply

Dry-run first:

```bash
./env/Scripts/python.exe backend/tools/multi_source_driver_image_manager.py apply
```

The dry-run does not connect to Firestore and does not change files. It reports how many complete six-image driver sets are ready. Drivers with fewer than six staged slots are held back.

After checking `staged_review.html` and the dry-run summary, apply:

```bash
./env/Scripts/python.exe backend/tools/multi_source_driver_image_manager.py apply --apply
```

A timestamped backup is created under:

```text
data/driver_image_manager_backups/<timestamp>/
```

The backup includes the previous image files, the two CSV files and a JSON snapshot of the affected `driver_media` documents. The Firestore update is a single batch for the complete driver documents in that run.

## 6. Rebuild and verify TrackSide

```bash
docker compose --env-file .env up -d --build backend frontend
```

Then verify a few updated media endpoints, for example:

```bash
curl.exe -s http://localhost:8080/api/driver-media/current/isack-hadjar
curl.exe -s http://localhost:8080/api/driver-media/current/oscar-piastri
curl.exe -s http://localhost:8080/api/driver-media/legacy/ayrton-senna
```

Hard-refresh the browser with `Ctrl + Shift + R` and inspect Current and Legacy profiles.

## 7. Reruns and rate limits

- A 429 from an API provider opens a provider circuit breaker for the rest of that discovery run. The script proceeds to the next provider rather than making repeated requests to the limited API.
- A 429 from an image host pauses that host for the rest of the staging run. Other approved source hosts are tried for the same slot.
- The recorded `Retry-After` value is kept in the error output. Do not hammer a blocked host; start a later run after its indicated cooldown.
- If all approved candidates for a slot fail, that slot remains unstaged. The existing live image is not changed. Approve another candidate and run `stage` again.
- Commons candidates can now use the preview/thumbnail host as a download fallback when the original upload host is rate-limited. Check `Downloaded Host` in `stage_report.csv` to see which host actually served the staged bytes.
- The staging allowlist accepts direct Wikimedia Commons results. It blocks Flickr-labelled rows and Flickr-hosted URLs only. Do not remove Commons approval rows merely because their image files are hosted on `upload.wikimedia.org`.
- Use `--delay` to slow discovery further. Requests are serial; no parallel bulk scraping is used.
- Openverse's API terms disallow scraping its dataset. This tool uses the documented search API with one specific driver/slot query at a time; do not expand it into page crawling or exhaustive catalogue harvesting.

## 8. What the package does not promise

Not every driver or slot will necessarily have multiple openly licensed photographs available. The tool will report missing or unverified slots rather than fetching a random, copyrighted or poorly attributed image to force the count to 288. It also does not use Google Images as a download source.

## Tests

The package includes local tests for the 48-driver/288-slot catalog, identity filtering, licence allowlisting, source-host diversity and image payload validation. Run them from the extracted package root:

```bash
./env/Scripts/python.exe -m unittest discover -s backend/tools/tests -v
```

The tests do not call external image APIs or write to Firestore.

## Provider documentation

- Openverse API: <https://api.openverse.org/v1/> and <https://docs.openverse.org/api/reference/authentication_and_throttling.html>
- Openverse source names: <https://api.openverse.org/v1/images/stats/> (only use exact values returned here if adding server-side `source`/`excluded_source` filters).
- Wikimedia API rate limits: <https://www.mediawiki.org/wiki/Wikimedia_APIs/Rate_limits>
- Wikimedia API etiquette: <https://www.mediawiki.org/wiki/API:Etiquette>


## Troubleshooting zero candidates

After discovery, inspect `data/driver_image_manager/discovery_report.csv`:

- `Openverse Raw Results = 0` means Openverse returned no matches for the queries that were tried.
- `Openverse Raw Results > 0` and `Openverse Accepted = 0` means results were returned but rejected by source, licence, attribution, dimensions or driver-identity validation.
- The equivalent `Commons Raw Results` and `Commons Accepted` columns explain the direct Commons result path.
- `Search Queries Tried` records the identity-first queries and their slot hints.
- `Errors` contains HTTP and provider validation errors. A successful empty search is not treated as an API error.

The manager does not send a guessed `excluded_source` parameter; it rejects Wikimedia/Flickr-derived Openverse results locally. If Commons is skipped, configure a real `TRACKSIDE_CONTACT` as described above. Do not use a placeholder GitHub URL.


### Temporary Commons-only discovery when Openverse is rate-limited (v7)

If the discovery report shows Openverse HTTP 429 with a long `Retry-After`, do not invoke Openverse again during that period. Use this command to test three known current drivers via Commons only (replace the contact with an address or project URL you control):

```bash
./env/Scripts/python.exe backend/tools/multi_source_driver_image_manager.py discover \
  --scope all \
  --include-driver-slugs charles-leclerc,fernando-alonso,max-verstappen \
  --exclude-driver-slugs alexander-albon \
  --providers commons \
  --candidates-per-slot 4 \
  --per-provider 8 \
  --minimum-hosts 1 \
  --delay 1.2 \
  --contact "mailto:YOUR_REAL_EMAIL"
```

The command stops early with a clear error if Commons is selected without a real contact. Inspect `discovery_report.csv` and `candidates.csv`; only after the smoke test produces sensible candidates should you run the same provider selection for all 47 drivers. Commons-only mode is a temporary fallback and does not establish the desired independent-provider diversity; restore Openverse after its rate-limit cooldown expires.
