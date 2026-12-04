# TrackSide QA + Deploy + Gallery Retirement Patch

Target project: `C:\F1`  
Firebase project: `f1-info-87b20`

This is an overlay patch, not a replacement repository. It adds a browsable manual QA Test Centre, Vercel/Render deployment instructions, Adobe Express video prompts, an export-based Firestore audit, and removes gallery rendering/importing from driver and team profiles while preserving one main image per profile and the single circuit layout image.

## Included

### Frontend

- `frontend/src/pages/Tests.jsx` + `Tests.css`: 71-case manual QA console with module/status/priority/search filters, expandable steps, locally saved results and notes, progress totals, and CSV export.
- `frontend/src/data/testCases.js`: navigation, page-level, API, voice, data-quality, deployment, security, responsive and accessibility cases based on the TrackSide routes and supplied 2026-12-04 Firestore export.
- `frontend/src/App.jsx`: adds `/tests` and preserves existing routes and the global Voice Assistant.
- `frontend/src/components/NavBar.jsx`: adds a QA Tests navigation link.
- `frontend/src/pages/Driver.jsx`: keeps one primary portrait and the ELO chart; removes the gallery import, hard-coded Yuki gallery and gallery renderer.
- `frontend/src/pages/Team.jsx`: keeps one primary team/car/logo visual and team details; removes the hard-coded Red Bull gallery and gallery renderer.
- `frontend/src/pages/Circuit.jsx`: keeps one primary circuit layout image and circuit facts; no gallery component was present in this page.
- `frontend/vercel.json`: Vite SPA rewrite for React Router routes.

### Backend

- Six profile API routes filter gallery-only keys from JSON responses while preserving singular main image fields and all existing route paths.
- `backend/services/profile_payload.py`: recursive gallery-field response filter.
- `backend/tools/seed_media_galleries.py`: safe deprecation stub; no Firebase Storage upload or Firestore write is performed.
- `backend/tests/test_profile_payload.py`: tests for gallery filtering and preservation of primary image fields.

### Documentation

- `docs/DEPLOYMENT_AND_VIDEO_GUIDE.md`: Vercel + Render steps and complete Adobe Express prompts, timeline, captions and posting checklist.
- `docs/FIRESTORE_EXPORT_AUDIT.md`: audit findings from the user-supplied recursive JSON export dated 2026-12-04.

## Install into `C:\F1`

1. Back up the repository or create a Git commit.
2. Extract the ZIP to `C:\F1\TrackSide_QA_Deployment_Gallery_Removal_Patch`.
3. Open CMD and copy files into the existing repository:

```cmd
cd /d C:\F1

copy /Y TrackSide_QA_Deployment_Gallery_Removal_Patch\frontend\src\App.jsx frontend\src\App.jsx
copy /Y TrackSide_QA_Deployment_Gallery_Removal_Patch\frontend\src\components\NavBar.jsx frontend\src\components\NavBar.jsx
copy /Y TrackSide_QA_Deployment_Gallery_Removal_Patch\frontend\src\pages\Driver.jsx frontend\src\pages\Driver.jsx
copy /Y TrackSide_QA_Deployment_Gallery_Removal_Patch\frontend\src\pages\Team.jsx frontend\src\pages\Team.jsx
copy /Y TrackSide_QA_Deployment_Gallery_Removal_Patch\frontend\src\pages\Circuit.jsx frontend\src\pages\Circuit.jsx
copy /Y TrackSide_QA_Deployment_Gallery_Removal_Patch\frontend\src\pages\Tests.jsx frontend\src\pages\Tests.jsx
copy /Y TrackSide_QA_Deployment_Gallery_Removal_Patch\frontend\src\pages\Tests.css frontend\src\pages\Tests.css
if not exist frontend\src\data mkdir frontend\src\data
copy /Y TrackSide_QA_Deployment_Gallery_Removal_Patch\frontend\src\data\testCases.js frontend\src\data\testCases.js
copy /Y TrackSide_QA_Deployment_Gallery_Removal_Patch\frontend\vercel.json frontend\vercel.json

copy /Y TrackSide_QA_Deployment_Gallery_Removal_Patch\backend\services\profile_payload.py backend\services\profile_payload.py
copy /Y TrackSide_QA_Deployment_Gallery_Removal_Patch\backend\api\driver.py backend\api\driver.py
copy /Y TrackSide_QA_Deployment_Gallery_Removal_Patch\backend\api\drivers.py backend\api\drivers.py
copy /Y TrackSide_QA_Deployment_Gallery_Removal_Patch\backend\api\team.py backend\api\team.py
copy /Y TrackSide_QA_Deployment_Gallery_Removal_Patch\backend\api\teams.py backend\api\teams.py
copy /Y TrackSide_QA_Deployment_Gallery_Removal_Patch\backend\api\circuit.py backend\api\circuit.py
copy /Y TrackSide_QA_Deployment_Gallery_Removal_Patch\backend\api\circuits.py backend\api\circuits.py
copy /Y TrackSide_QA_Deployment_Gallery_Removal_Patch\backend\tools\seed_media_galleries.py backend\tools\seed_media_galleries.py
copy /Y TrackSide_QA_Deployment_Gallery_Removal_Patch\backend\tests\test_profile_payload.py backend\tests\test_profile_payload.py
```

4. The `render.yaml` supplied is at patch root. Compare it with your current `C:\F1\render.yaml` and use the version in the ZIP if you want the same Render Blueprint documented in the deployment guide. It selects a paid plan and persistent disk; review pricing before deployment.

## Remove the old gallery component files

Before deleting these, check that no other page imports the component:

```cmd
findstr /S /N /I /C:"MediaGallery" frontend\src\*.jsx frontend\src\*.js
```

The updated Driver and Team pages do not use `MediaGallery`; Circuit uses only its single track-layout visual. If the search returns no import or render references, delete:

```cmd
del frontend\src\components\MediaGallery.jsx
del frontend\src\components\MediaGallery.css
```

Do not remove the primary image fields `imageUrl`, `imageurl`, `logoUrl` or `carImageUrl`. The backend filter only strips gallery-array keys (`galleryImages`, `photoGallery`, `images`, `gallery`, etc.) from profile API responses. It does not delete Firestore fields, Firebase Storage objects or image files.

The old `backend/tools/seed_media_galleries.py` is replaced with a disabled stub to prevent accidental future gallery uploads. Running it prints that gallery import is retired and performs no writes.

## Validate locally

### Backend unit test

```cmd
cd /d C:\F1\backend
..\env\Scripts\python.exe -m unittest discover -s tests -p "test_profile_payload.py" -v
```

If you use a different environment, replace `..\env\Scripts\python.exe` with the interpreter you normally use for the backend.

### Frontend build

```cmd
cd /d C:\F1\frontend
npm ci
npm run build
```

### Docker rebuild

From `C:\F1`:

```cmd
docker compose up -d --build backend frontend
```

Then open `/tests` on your local site. The QA Test Centre stores pass/fail/blocked status and notes in the browser's localStorage. Use **Export results CSV** to save a run. The results are local to that browser; this patch does not add a shared QA database or authentication system.

## Firestore handling

The supplied export is a read-only snapshot with 1,199 documents across 11 collections. Findings are documented in `docs/FIRESTORE_EXPORT_AUDIT.md`. No Firestore data is modified by this patch. See `docs/DEPLOYMENT_AND_VIDEO_GUIDE.md` for deployment and video production steps.
