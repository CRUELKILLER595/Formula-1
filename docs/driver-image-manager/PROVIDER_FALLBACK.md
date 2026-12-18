# Provider fallback model

1. Openverse is queried first through its documented image-search API. Queries start with the driver's full name and known aliases; a short slot hint is tried only as a secondary query. Results identified as Wikimedia- or Flickr-derived, or hosted on Wikimedia/Flickr image domains, are excluded. This keeps the source set limited to other openly licensed providers indexed by Openverse.
2. Wikimedia Commons is queried directly as the second provider when `TRACKSIDE_CONTACT` is configured.
3. Candidate records are checked for driver identity and an approved licence, then ranked by slot relevance and diversified by image host. The discovery report records raw and accepted results per provider so empty searches can be distinguished from candidates rejected by validation.
4. During staging, the first approved candidate that downloads and validates is used. An HTTP 429 opens a host-level circuit breaker for the rest of that run; the next approved candidate from another host is attempted.
5. If all approved candidates fail, the slot is marked failed and is not published. Existing live media remains unchanged.

Discovery API rate limits and image-host rate limits are tracked separately. A provider API returning 429 is paused for that discovery run. An image CDN returning 429 is paused for that staging run. The received `Retry-After` is recorded and the same limited host is not retried repeatedly in that process.

No paid photo-provider API key is required. Openverse access token is optional; direct Commons requests require a configured contact string.


## Openverse source filtering

Do not hard-code an `excluded_source` value unless it was verified against the live Openverse `/v1/images/stats/` endpoint. The manager filters known unwanted providers locally using each returned record’s provider, source and URLs. This avoids an invalid source slug causing HTTP 400 for every driver slot.


## v5 download URL fallback

Each approved candidate may carry two URLs: `Image URL` (the original asset) and `Preview URL` (a resized preview or thumbnail). Staging tries the original first, then the preview URL if it is HTTPS and resolves to a different host. This enables Commons files to fall back from `upload.wikimedia.org` to `thumb.wikimedia.org` when only the original host is returning HTTP 429. The preview derivative remains under the same source-page attribution/licence record; the stage report records the actual `Downloaded URL` and `Downloaded Host`. A 429 pauses only the affected hostname for the run.
