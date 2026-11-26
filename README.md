# रेलPulse — Dynamic Forecast of Expected Time of Arrival for Coaching Trains

**Live:** [https://railpulse.n3ro.in](https://railpulse.n3ro.in)

RailPulse is a full-stack railway tracking and ETA forecasting platform that goes beyond static location or current delay. It estimates when a train will arrive at upcoming stations using a Random Forest Regressor with split conformal uncertainty intervals, delay recovery intelligence, and route-level delay propagation.

---

## Key Features

- **Mode A — Live Tracking (RailRadar)**:
  - Search-triggered live fetching behind Django (API key stays server-side).
  - Auto-imports `Train`, `Station`, `Route`, `TrainSchedule`, and `ScheduleStop` records into PostgreSQL when a 4–5 digit train number is searched.
  - 2-minute Redis cache (`RAILRADAR_CACHE_SECONDS`), concurrent request locking, active-viewer heartbeat (`ActiveTrackingSession`), and a monthly quota safety cap (`80/100`).
- **Mode B — Offline Simulation Mode**:
  - Independent, clock-based simulation sessions using saved timetables (0 external API calls).
  - Controls for pause/resume/reset, `1x / 2x / 5x` playback speed, `0.5x–2x` train speed multiplier, `±5 min` delay adjustment, unexpected halts, and manual station advance.
  - Generates `SIMULATION`-labelled observations kept strictly separate from `LIVE` data.
- **Central ETA Prediction Engine**:
  - **Next-Station ETA Forecast**: Random Forest Regressor (`next-station-delay-rf-2026-11-sample-v2`) trained on chronological Indian Railways data (Holdout MAE `6.59 min` vs. `7.511 min` carry-forward baseline).
  - **Split Conformal Uncertainty**: Calibrated 80% interval (`±9.11 min` half-width, `79.6%` empirical coverage on `142,132` unseen holdout samples).
  - **Delay Recovery Intelligence**: `Current Delay − Predicted Delay` (framed as an estimate, not a guarantee).
  - **Delay Propagation & Route Map**: Interactive Recharts observed-vs-predicted delay chart, collapsible halt timeline, and Leaflet + OpenStreetMap route map.
- **Unified Authentication & Admin Dashboard**:
  - Optional user signup with email verification (`Resend`), password reset, and recent searches (latest 3).
  - Single unified `/login` page for both travelers (`USER`) and the configured administrator (`ADMIN`).
  - `/admin-dashboard` protected by `IsConfiguredAdmin` for quota monitoring, ML telemetry, user/train management, RailRadar import, and zero-quota Parquet seeding.

---

## Tech Stack

- **Frontend:** React, Vite, Tailwind CSS, React Router, Axios, Recharts, Leaflet + OpenStreetMap, Lucide icons
- **Backend:** Python, Django, Django REST Framework, Gunicorn, Celery, Celery Beat
- **Data & Cache:** Neon PostgreSQL, Redis
- **ML:** Pandas, NumPy, Scikit-learn, Joblib, PyArrow, Jupyter
- **External Services:** RailRadar API, Resend
- **Deployment:** Docker Compose, Nginx, Caddy (HTTPS) on AWS EC2

---

## Run Locally

Requirements: Python 3.11+ (tested on 3.14), Node.js 20.19+, and Docker (for Redis).

### 1. Start Redis
```sh
docker compose up -d redis
```

### 2. Start Backend
```sh
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_trains_from_parquet --limit 50   # optional: loads 50 real schedules with 0 API calls
python manage.py createsuperuser                       # must match ADMIN_EMAIL in .env
python manage.py runserver
```

*(Optional)* Start Celery worker & beat in another terminal:
```sh
cd backend && source .venv/bin/activate
celery -A config worker -l info
celery -A config beat -l info
```

### 3. Start Frontend
```sh
cd frontend
npm install
npm run dev
```

Open the URL printed by Vite (`http://localhost:5173`).

---

## Retrain the ML Model (Optional)

```sh
cd ml
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m src.train_model
```

This runs the chronological train/calibration/holdout split and writes `ml/artifacts/next_station_delay.joblib`.

---

## Production Deployment (Docker Compose + EC2)

`docker-compose.yml` runs 5 services: `redis`, `backend` (Gunicorn), `celery_worker`, `celery_beat`, and `frontend` (Nginx).

```sh
cp .env.example .env   # fill in production values (DJANGO_DEBUG=false, DATABASE_URL, RESEND_API_KEY, RAILRADAR_API_KEY)
docker compose up -d --build
```
