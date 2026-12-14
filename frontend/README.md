# DataMiner frontend

A small React (Vite) UI for the DataMiner API.

## Run it

1. Start the API from `backend/` so it listens on `http://localhost:8000`.
2. In this folder:

   ```sh
   npm install   # first time only
   npm run dev
   ```

3. Open http://localhost:5173.

In development, Vite forwards every request under `/api` to the API
(see `vite.config.js`), so the backend doesn't need CORS. To point at a
different server, set `VITE_API_URL`; the backend will then need CORS
for this origin.

## Layout

- `src/api.js`: every backend call lives here
- `src/pages/DocumentsPage.jsx`: upload, list (paginated), find, delete, account
- `src/pages/AnalyticsPage.jsx`: placeholder for the analytics work
