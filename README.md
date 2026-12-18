# STP Wireless Energy Monitoring & Electrical Parameter Analysis

Industrial monitoring application for a sewage treatment plant. It receives electrical measurements from a Selec MFM384-C through an ESP32-S3 LoRa receiver, stores them in PostgreSQL, and presents them in a React SCADA dashboard.

ThingSpeak is not used. The hosted target is:

- Site: https://stpenergymonitoring.hitachi.stvincentngp.edu.in
- FTP host: win5212.site4now.net
- FTP user: stpenergy
- PostgreSQL: pg8001.site4now.net:6432
- Database login: a2df89_stpen

The database password and the FTP password are never written into source code. Enter the database password in **Hosting & Database** after login. It is encrypted on the server and is not returned to the browser.

## What the dashboard shows

25 electrical parameters in seven groups: voltage, current, power, power factor, frequency, energy and power quality. Average voltage THD is calculated as `(THD V1N + THD V2N + THD V3N) / 3` only when all three phase readings exist. Missing values stay missing. They are never replaced with zero.

Readings are labelled `live`, `simulated`, `historical`, `partial`, `invalid`, `stale` or `unavailable`. A green live indicator is used only for a fresh meter packet.

## Run locally

```powershell
cd backend
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
cd ..
copy .env.example .env
# Set ADMIN_PASSWORD, JWT_SECRET and INGEST_API_KEY.
cd backend
..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

In another terminal:

```powershell
npm install
npm run dev
```

Open http://localhost:5173.

The checked-in local `.env` enables `DEMO_MODE` against SQLite so the interface can be reviewed without a meter. Those rows are labelled simulated. Set `DEMO_MODE=false` before connecting a real meter or the hosted database. Demo rows are not written to PostgreSQL.

Local sign-in uses the admin username and password in `.env`. That file stays on this computer and is not part of the GitHub copy.

API documentation is served at http://127.0.0.1:8000/docs.

## Tests

```powershell
cd backend
..\.venv\Scripts\python.exe -m pytest -q
```

## Deploy the dashboard

Site4Now shared Windows hosting serves the static React build. It does not keep a Python process running, so the FastAPI service needs a machine that stays on (a plant PC or a small server) and can reach `pg8001.site4now.net:6432`.

1. Build the frontend: `npm run build`. The files are in `dist/`.
2. Upload `dist/` to the FTP site root. `web.config` is included so IIS routes refresh back to `index.html`.
3. Run the backend on the plant computer with `DATABASE_URL` still on SQLite until the hosted password is saved, or set a full PostgreSQL URL in the environment.
4. If the API is not on the same host as the website, set `apiUrl` in `public/config.json` to the API origin, for example `https://api.example.com`. The dashboard reads that file when the page loads, so it can be changed on the server without rebuilding. The origin must already be listed in `CORS_ORIGINS`. An HTTPS website cannot call an HTTP API.

Confirm the database name in the Site4Now panel. `a2df89_stpen` is the login id and the default database name used here.

## Receiver

See `docs/ESP32_RECEIVER_INTEGRATION.md`. LoRa reception must not wait on the HTTP post. The Modbus map and the existing LoRa packet are left unchanged.
