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

## 3. Discover candidates for all 48 drivers

First, make sure Commons has a real project contact. Use a public project issue page or an email address you control:

```bash
export TRACKSIDE_CONTACT="https://github.com/YOUR_ACCOUNT/YOUR_TRACKSIDE_REPO/issues"
```

Replace the example with your actual project contact. You can also set `TRACKSIDE_CONTACT` in the root `.env` or pass `--contact "..."` to the command. Without it, Commons is deliberately skipped; Openverse still runs.

First, a one-driver smoke test is available. The example searches Alexander Albon, including the public-name alias “Alex Albon”:

```bash
./env/Scripts/python.exe backend/tools/multi_source_driver_image_manager.py discover --limit-drivers 1 --per-provider 8 --candidates-per-slot 4 --minimum-hosts 2 --delay 1.2
```

The discovery report records how many raw results each provider returned, how many passed identity/licence/image checks, and the exact queries tried. This makes “provider returned nothing” distinguishable from “provider returned results but all were rejected by validation”.

That test writes a small candidate set and replaces the previous discovery output. Once the provider setup is correct, run the full catalog (remove `--limit-drivers 1`):

```bash
./env/Scripts/python.exe backend/tools/multi_source_driver_image_manager.py discover --scope all --candidates-per-slot 4 --minimum-hosts 2 --delay 0.8
```

The default catalog has 48 drivers and 288 slots: one profile image and five gallery images per driver. The script searches broad driver-name queries first, then a short slot-specific hint; it produces:

```text
data/driver_image_manager/candidates.csv
 data/driver_image_manager/discovery_report.csv
 data/driver_image_manager/review_candidates.html
```

Open the review page:

```bash
explorer.exe data/driver_image_manager/review_candidates.html
```

The page shows candidate previews, source provider, creator, licence, source host, identity score and slot relevance. Open each source page when attribution or licence terms need confirmation.

### Approve alternatives

For each slot, approve **one or more** candidate options. Approving more than one option—ideally from different source hosts—is what enables download failover if the first host returns 429. The downloader uses the first approved candidate that successfully downloads and passes image validation.

Click **Download approved_candidates.csv** in the review page. Move the downloaded file into:

```text
data/driver_image_manager/approved_candidates.csv
```

For example, when your browser saves it to the Windows Downloads folder:

```bash
cp ~/Downloads/approved_candidates.csv data/driver_image_manager/approved_candidates.csv
```

You can also edit `candidates.csv` directly and copy it to `approved_candidates.csv`, changing `Use` to `YES` for the approved candidate rows.

## 4. Stage approved images (no live changes)

```bash
./env/Scripts/python.exe backend/tools/multi_source_driver_image_manager.py stage --approved data/driver_image_manager/approved_candidates.csv
```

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
- If all approved candidates for a slot fail, that slot remains unstaged. The existing live image is not changed. Approve another provider's candidate and run `stage` again.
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
