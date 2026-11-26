# रेलPulse

A learning project for train tracking and next-station ETA forecasting. The codebase uses a modular Django application and a separate React/Vite frontend.

## Phase 2 foundation

- `backend/` contains Django and Django REST Framework. SQLite is used for now so the project runs locally without managed database credentials.
- `frontend/` contains React, Vite, Tailwind CSS, React Router, Axios, Recharts, and Lucide icons.
- The Vite development server forwards `/api` requests to Django on port 8000.
- `/api/health/` is a small connectivity endpoint. It is not a train API.

## Local Redis

Redis runs in Docker Compose and binds only to this computer's loopback address on port `6380` (port `6379` was already in use). Start it with `docker compose up -d redis`; stop it with `docker compose down`. Its local data is kept in the named `redis_data` volume. Django uses `redis://localhost:6380/0`.

## Phase 3 railway foundation

- The custom email-based user model is configured before the first migration. Public user creation defaults to the `USER` role; the superuser creation command grants `ADMIN`.
- Railway reference data is represented by trains, stations, reusable ordered routes, train schedules, and scheduled stops.
- Django admin has searchable listings and inline editing for route stations and schedule stops.
- Set `DATABASE_URL` to a PostgreSQL connection URL to use Neon. SQLite remains the default for local learning and setup.

## Phase 4 train search

- `GET /api/trains/?q=...` searches active train numbers and names, route names, or exact station codes. It returns up to 20 matches and includes any active route/schedule summaries.
- The frontend search is served at the Vite home page and calls Django through the Vite `/api` proxy. The development proxy also forwards `/admin` and `/static` so you can manage railway records without exposing credentials to React.
- Search results come from the database; the app does not invent or preload railway data. Add stations, routes and their ordered stations, trains, schedules, and schedule stops in Django admin.

## Phase 5 simulation

- Choose an active train schedule at `/simulation`. The schedule needs at least two ordered stops, a departure time at the first station, and an arrival or departure time for each later station.
- Each run has a UUID session, a copied timetable snapshot, a separate simulation state, an event history, and `SIMULATION`-labelled observations. Editing the original schedule will not change a session already in progress.
- The simulation clock advances through explicit API requests; no worker sleeps during a journey. Pause and reset are available, playback speed is 1x/2x/5x, train speed scales route progress separately, and controls can add delay or a temporary halt.
- API flow: `GET /api/simulations/options/`, `POST /api/simulations/` with `schedule_id`, then `POST /api/simulations/<id>/actions/` with an action such as `advance`, `pause`, `resume`, `reset`, `delay`, `halt`, or `next_station`.
- Synthetic observations are stored in their own table and returned with `source: SIMULATION`; they are not live tracking records or model training data.

## Phase 7 prediction model integration

- Train the first next-station delay model with `cd ml && .venv/bin/python -m src.train_model`. It writes a versioned local artifact to the ignored `ml/artifacts/next_station_delay.joblib` path.
- `POST /api/predictions/next-station-delay/` accepts point-in-time features and returns an experimental delay estimate and model version. It returns HTTP 503 with `code: eta_model_unavailable` if the artifact is unavailable.
- Live tracking calls the same prediction service when it has the required reported departure and next-station schedule inputs. Prediction history is not yet persisted in a dedicated model.

## Phase 8 prediction insights — partial

- Delay recovery uses `current reported delay - predicted next-station delay`. Positive values mean expected recovery; negative values mean expected additional delay. The UI labels this as an estimate, not a guarantee.
- Prediction uncertainty intervals and the station-wise delay propagation chart are not implemented yet. Do not infer confidence percentages from the current model.

## Phase 9 admin identity and access

- Public train search, live tracking, and simulation do not require accounts. There is no public registration or login flow by design.
- `ADMIN_EMAIL` in `.env` selects the one email allowed to create and access the admin account. Create it interactively with `cd backend && .venv/bin/python manage.py createsuperuser`; the password is never stored in `.env`.
- `/admin/` requires an active superuser with the `ADMIN` role whose email matches `ADMIN_EMAIL`. Admin screens manage railway records, users, live observations, and RailRadar request logs.
- Account verification token model/service/serializer code exists, but without public accounts it is currently unused and has no API views or routes.

## Phase 10 live tracking

- `GET /api/tracking/trains/<train-number>/live/` fetches the current run; `?date=YYYY-MM-DD` optionally specifies the journey date. Only Django calls RailRadar, keeping the key server-side.
- Successful responses are cached in Redis for `RAILRADAR_CACHE_SECONDS` (120 seconds by default). A per-train lock prevents overlapping refresh requests, and a monthly safety limit defaults to 80 requests.
- Normalized `LIVE` observations and provider request logs are stored separately from simulation records. Refresh is user-triggered; active viewing sessions and automatic refresh are not implemented.

## Phase 11 background work — not started

- Celery and Celery Beat are not configured. Planned work includes refresh for actively viewed trains, cleanup tasks, and API usage analytics.

## Phase 12 deployment — not started

- Production Dockerfiles, Nginx, Gunicorn configuration, production settings, and a full application Compose stack remain to be added.

## Run locally

Requirements: Python 3.11 or newer and Node.js 20.19+ (or 22.12+).

In one terminal:

```sh
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

In another terminal:

```sh
cd frontend
npm install
npm run dev
```

Open the URL printed by Vite. The Django admin is available at `/admin/` through Vite (or `http://127.0.0.1:8000/admin/` directly). The API search endpoint is `http://127.0.0.1:8000/api/trains/?q=...` and its health endpoint is `http://127.0.0.1:8000/api/health/`.

## Configuration

Copy `.env.example` to `.env` and fill in credentials locally. Settings load that root `.env` file; never commit it or put service credentials in frontend code. Leave `DATABASE_URL` blank to use SQLite. Set it to your Neon PostgreSQL connection string to use Neon. Email uses Django's console backend until `RESEND_API_KEY` is set, then sends over Resend SMTP. RailRadar settings are used only when a user explicitly requests live status; the API key is never sent to React, and no requests are made during startup.

## Roadmap

Phases 1–12 are now implemented:
- **Phase 8 (Prediction insights & charts)**: Split conformal prediction intervals (`ml/src/train_model.py`), station-wise delay propagation chart (`Recharts`), and Leaflet + OpenStreetMap station route map.
- **Phase 9 (Accounts & recent searches)**: Optional user registration with email verification (`AccountActionToken`), password reset, session login/logout, backend `IsConfiguredAdmin` enforcement, and per-user `RecentSearch` history (latest 3).
- **Phase 11 (Celery & admin analytics)**: Celery worker + Beat (`config/celery.py`), active-viewer heartbeat (`ActiveTrackingSession`) for search-triggered refreshes, periodic cleanup, and `/admin-dashboard` (`apps/analytics`).
- **Phase 12 (Deployment)**: `backend/Dockerfile`, `frontend/Dockerfile`, `deployment/nginx/default.conf`, and full-stack `docker-compose.yml` (Redis, Gunicorn, Celery worker, Celery beat, Nginx).
