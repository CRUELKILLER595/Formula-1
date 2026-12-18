# Patch notes — v4 Commons approval fix

The v3 staging validator accidentally reused the Openverse source-exclusion filter for already-approved rows. That filter correctly removes Wikimedia-indexed results returned by Openverse, but it also rejected direct Wikimedia Commons candidates—the very provider the manager uses as its fallback.

Changes:
- Added a staging-specific source filter that removes Flickr-labelled rows and Flickr-hosted URLs only.
- Direct Wikimedia Commons candidates (`upload.wikimedia.org`, Commons source pages) are now allowed through approval and staging.
- Openverse still filters Wikimedia- and Flickr-indexed results locally, preserving the intended provider separation.
- Improved the no-eligible-candidate error message.
- Added tests proving that Flickr approvals are rejected, Openverse and direct Commons approvals are accepted, and all six rows in the proposed Alexander Albon selection pass the staging eligibility filter.

Validation:
- 27 unit tests pass.
- The actual proposed Alexander Albon CSV was loaded through the new `read_approved()` implementation: all six rows were accepted.
- No image downloads, frontend files, existing reports, or Firestore documents were changed during this fix.
