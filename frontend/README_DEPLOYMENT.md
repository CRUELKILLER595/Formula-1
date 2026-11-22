# TrackSide Frontend — UI and Vercel patch

## Included changes

- Site-wide light/dark mode toggle with saved preference.
- Updated navigation and responsive layouts.
- Team-coloured names/cards and redesigned driver/constructor leaderboards.
- Randomized Formula One homepage carousel using individually attributed Wikimedia Commons images.
- Driver/team photo galleries that read Firestore `galleryImages` entries.
- Yuki Tsunoda full-body generated portrait and a starter gallery including an on-track RB21 image.
- A structured head-to-head comparison UI for the existing comparison API payloads.
- AI chat sends the recent conversation history to the conversational backend agent and shows the read-only tools it used.
- Vercel SPA rewrites for React Router deep links.

## Apply locally

Extract the ZIP into the existing `C:\F1\frontend` directory, preserving folder paths. Review the changed files before overwriting your local source.

Install and build:

```powershell
cd C:\F1\frontend
npm ci
npm run build
```

The package specifies Node `>=22.22.0` because the current locked `react-router` package requires that version. Use Node 22.22 or newer for the local and Vercel builds.

## Local environment

Copy `.env.example` to `.env.local` and set:

```env
VITE_API_BASE_URL=http://127.0.0.1:5000
```

## Vercel

- Import the repository into Vercel.
- Set the project Root Directory to `frontend`.
- Framework preset: Vite.
- Build command: `npm run build`.
- Output directory: `dist`.
- Add `VITE_API_BASE_URL` with the HTTPS URL of the Render backend.
- Redeploy after changing the environment variable.
- Add the Vercel production domain to the backend's `CORS_ORIGINS` value on Render.

`vercel.json` rewrites all application routes to `index.html`; deep links such as `/drivers/VER` and `/circuits/albert_park` can be opened directly.

## Driver and team galleries in Firestore

The profile pages read an optional `galleryImages` array. Each entry can be a string URL or an object with fields such as:

```json
{
  "url": "https://...",
  "caption": "Yuki Tsunoda driving the RB21",
  "attribution": "Photographer · CC BY-SA 4.0",
  "sourceUrl": "https://commons.wikimedia.org/wiki/File:...",
  "license": "CC BY-SA 4.0"
}
```

A separate backend seeding script and manifest are included in the combined patch folder. They require a rotated Firebase service-account key and `FIREBASE_STORAGE_BUCKET`; nothing is uploaded to your Firebase project by this build process.

## Image credits and terms

The homepage's remote carousel assets are CC-licensed Wikimedia Commons photos. The image object records the attribution, license family and file page URL. When downloading/re-hosting any photo, retain its attribution/license. CC BY-SA photos must be redistributed under the same or a compatible license if modified. Commons file pages also flag personality-rights limitations; these are editorial sports photography, not an endorsement or advertising asset.
