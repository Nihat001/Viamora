# Viamora

Phase 3 foundation for the thesis project "Web-based Travel Planning and Recommendation Application".

This repository contains:

- `backend/`: FastAPI, SQLAlchemy, Alembic, PostgreSQL, JWT authentication
- `frontend/`: React + Vite client with protected routes and trip management UI

## Phase 3 Scope

Implemented in this phase:

- user registration and login
- JWT-protected backend endpoints
- protected frontend routes with persisted auth state
- user profile lookup via `GET /users/me`
- trip CRUD for authenticated users
- lightweight `trip_days` and `itinerary_items` tables for future phases
- user preference retrieval and update
- day-by-day trip planning with itinerary item CRUD
- Google Places-powered destination/place search and itinerary place attachment

Not implemented yet:

- recommendation engine logic
- adaptive replanning
- chatbot logic
- Google Maps or OpenWeather integrations
- hotel or accommodation APIs

## Project Structure

```text
backend/
  app/
  alembic/
frontend/
  src/
```

## Backend Setup

1. Create a virtual environment:

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

2. Install dependencies:

```powershell
pip install -r requirements.txt
```

3. Create a backend environment file:

```powershell
Copy-Item .env.example .env
```

4. Update `DATABASE_URL` and `SECRET_KEY` in `backend/.env`.
5. Add your Google Maps Platform key:

```env
GOOGLE_MAPS_API_KEY=your-google-maps-api-key
```

Enable both Places API and Routes API for that key if you want Phase 5 and Phase 6 external integrations to work fully.

Use a standard CPython installation for local backend setup. MinGW/MSYS Python builds can fail to install native packages such as `pydantic-core`.

6. Run migrations:

```powershell
alembic upgrade head
```

7. Start the API server:

```powershell
uvicorn app.main:app --reload
```

The backend will run at `http://localhost:8000`.

## Frontend Setup

1. Open a second terminal and install dependencies:

```powershell
cd frontend
npm install
```

If PowerShell blocks `npm`, use:

```powershell
npm.cmd install
```

2. Create a frontend environment file:

```powershell
Copy-Item .env.example .env
```

3. Start the frontend:

```powershell
npm run dev
```

If PowerShell blocks `npm`, use:

```powershell
npm.cmd run dev
```

The frontend will run at `http://localhost:5173`.

## Optional PostgreSQL with Docker

If you do not already have PostgreSQL running locally, you can start one with Docker:

```powershell
docker compose up -d postgres
```

Use this backend connection string in `backend/.env`:

```env
DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/viamora
```

To run PostgreSQL and the backend together in containers:

```powershell
docker compose up -d postgres backend
```

The backend container automatically runs `alembic upgrade head` before starting Uvicorn.

## API Endpoints

- `GET /health`
- `POST /auth/register`
- `POST /auth/login`
- `GET /users/me`
- `GET /preferences/me`
- `PUT /preferences/me`
- `GET /places/search`
- `GET /places/{place_id}`
- `POST /trips`
- `GET /trips`
- `GET /trips/{trip_id}`
- `GET /trips/{trip_id}/days`
- `GET /trips/{trip_id}/attractions`
- `PUT /trips/{trip_id}/days/{trip_day_id}/reorder`
- `POST /trips/{trip_id}/days/{trip_day_id}/items`
- `GET /trips/{trip_id}/days/{trip_day_id}/items`
- `PUT /trips/{trip_id}`
- `DELETE /trips/{trip_id}`
- `GET /itinerary-items/{item_id}`
- `POST /itinerary-items/{item_id}/place`
- `DELETE /itinerary-items/{item_id}/place`
- `PUT /itinerary-items/{item_id}`
- `DELETE /itinerary-items/{item_id}`

## End-to-End Flow

1. Register a user.
2. Log in to receive a JWT.
3. The frontend stores the token and loads `GET /users/me`.
4. Update your profile-level travel preferences.
5. Create a trip from the protected create-trip page.
6. View trips on the dashboard.
7. Open a trip detail page and manage itinerary items day by day.
8. Search real attractions and places, then attach a selected place to an itinerary item.
