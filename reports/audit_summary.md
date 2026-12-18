# TrackSide driver image audit summary

Source: the user-uploaded `trackside_driver_media_audit.zip` (288 manifest/report slots, 291 image files).

## Audit result

| Category | Count |
|---|---:|
| REVIEW - DRIVER CONTEXT | 185 |
| REMOVE FROM GALLERY | 21 |
| FIX - SWAP SAME DRIVER SLOT | 20 |
| FIX - COMMONS REPLACEMENT | 19 |
| REVIEW - PROFILE | 17 |
| KEEP - RACE IMAGE | 10 |
| KEEP - DRIVER VISIBLE | 7 |
| MANUAL REVIEW REQUIRED | 4 |
| REVIEW - CROWD | 2 |
| REVIEW - NEAR DUPLICATE | 2 |
| REVIEW - TEAM DISPLAY | 1 |

## Proposed automatic repair

- **19 Commons replacements**: exact file pages, not search-result URLs. The repair script retrieves author, licence, dimensions and direct thumbnail URL from Commons at execution time.
- **10 same-driver swaps** (20 slots): use an already-downloaded person-focused image for the profile slot and move the car-focused image into its previous gallery slot.
- **21 gallery removals**: wrong subject, venue/signage, graphic/object, or clear duplicate. Files remain on disk; only Firestore gallery entries are removed.
- **4 manual-review cases**: no confident/rights-safe replacement found in this batch.

## Commons replacement files

| Driver | Slot | Commons file |
|---|---|---|
| Isack Hadjar | profile | `Isack Hadjar at the Melbourne Walk during the 2026 Australian Grand Prix (028A8753) (cropped).jpg` |
| Isack Hadjar | gallery-1 | `Isack Hadjar at the Melbourne Walk during the 2026 Australian Grand Prix (028A8749).jpg` |
| Oscar Piastri | profile | `Oscar Piastri 2025.jpg` |
| Oscar Piastri | gallery-1 | `Oscar Piastri 2024.jpg` |
| Carlos Sainz Jr | profile | `Carlos Sainz jr.JPG` |
| Yuki Tsunoda | profile | `Yuki Tsunoda 2025.png` |
| Michael Schumacher | profile | `Michael Schumacher.jpg` |
| Jim Clark | profile | `Jim Clark.jpg` |
| Kimi Raikkonen | profile | `Kimi Räikkönen portrait.jpg` |
| Nigel Mansell | profile | `NigelMansell.jpg` |
| Mika Hakkinen | profile | `Mika Hakkinen 2012 portrait.jpg` |
| Gilles Villeneuve | profile | `Gilles Villeneuve imola 1979 (cropped).jpg` |
| Ayrton Senna | gallery-1 | `Tullio Abbate and Ayrton Senna.jpg` |
| Jules Bianchi | profile | `Bianchi Jules.JPG` |
| Jochen Rindt | profile | `Rindt, Jochen 1968.jpg` |
| Graham Hill | gallery-2 | `Graham-hill.jpg` |
| James Hunt | profile | `James Hunt - Dutch GP 1976.jpg` |
| Emerson Fittipaldi | profile | `Emerson Fittipaldi.jpg` |
| Damon Hill | profile | `Damon Hill.jpg` |

## Same-driver profile/gallery swaps

| Driver | Slots |
|---|---|
| Lando Norris | `profile` ↔ `gallery-1` |
| Charles Leclerc | `profile` ↔ `gallery-5` |
| Pierre Gasly | `profile` ↔ `gallery-3` |
| Arvid Lindblad | `profile` ↔ `gallery-3` |
| Franco Colapinto | `profile` ↔ `gallery-1` |
| Nico Hulkenberg | `profile` ↔ `gallery-1` |
| Esteban Ocon | `profile` ↔ `gallery-1` |
| Lance Stroll | `profile` ↔ `gallery-4` |
| Juan Manuel Fangio | `profile` ↔ `gallery-3` |
| Stirling Moss | `profile` ↔ `gallery-4` |

## Manual review only

| Driver | Slot | Why it remains unchanged |
|---|---|---|
| Ryo Hirakawa | `profile` | The profile is a Haas car image. The available person image is partly obscured; no confidently verified better portrait was selected. |
| Oliver Bearman | `profile` | Profile is a car image; gallery image at the Melbourne Walk is not clearly enough identifiable from the contact sheet to move automatically. |
| Nelson Piquet | `profile` | Current set is mostly car-only. Commons portrait candidates found were either low-resolution or not legally clear for broad reuse; do not substitute Nelson Angelo Piquet (his son). |
| Carlos Reutemann | `profile` | Current profile is a car/race image. Avoid the Argentina-only public-domain scan because Commons notes possible restored US copyright; more licensing-safe portrait required. |

## Interpretation

The 185 `REVIEW - DRIVER CONTEXT` rows are not 185 proven wrong photos. Many depict the assigned driver’s race car/event context, but the driver is not visibly identifiable in the frame. They were left unchanged unless there was a clear mismatch or a safe profile swap/replacement. This avoids overcorrecting legitimate race imagery.

The current hero/card assets referenced by Firestore `drivers.imageurl` were not part of the uploaded ZIP. This audit and repair plan covers `frontend/public/driver-images` and the separate `driver_media` documents only; it does not rewrite `drivers.imageurl`.

## Contact sheets

Open `contact_sheets/current_1.jpg` through `current_4.jpg` and `contact_sheets/legacy_1.jpg` through `legacy_4.jpg`. Each sheet shows up to 4 drivers, with profile + five gallery slots.
