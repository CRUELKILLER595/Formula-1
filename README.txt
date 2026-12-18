TrackSide — Current Drivers Full Image CSS

This small overlay changes only Current Drivers directory cards.
It uses object-fit: contain and disables the shared hover zoom so Firestore
imageurl portraits are shown in full. Legacy directory card styling is unchanged.

Git Bash installation from C:\F1:

  cd /c/F1

Copy these two files from the extracted patch folder into the matching paths:

  frontend/src/pages/CurrentDrivers.jsx
  frontend/src/pages/CurrentDriversImages.css

The patched CurrentDrivers.jsx imports CurrentDriversImages.css after
CurrentDrivers.css. No other file changes are required.

Then rebuild:

  docker compose --env-file .env build frontend
  docker compose --env-file .env up -d --no-deps --force-recreate frontend
