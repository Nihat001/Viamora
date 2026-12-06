# Viamora

![Viamora logo](frontend/src/assets/logos/logo-main-transparent.png)

Plan a trip around your interests, see why places are recommended, and adjust an itinerary when the weather changes. [Explore the trip planner in screenshots](https://nihat001.github.io/#travel-case-study)

Viamora is a full-stack travel planning application with authentication, preferences, trip planning, itinerary management, place search, weather-aware planning, route context, explainable recommendations, adaptive replanning, accommodation selection, AI chatbot support, and an admin dashboard.

This project was developed as a BSc thesis project at Eötvös Loránd University, Faculty of Informatics.

## Technology Stack

- Frontend: React, Vite
- Backend: FastAPI, SQLAlchemy, Alembic
- Database: PostgreSQL
- Testing: pytest
- External services: Google Maps/Places, OpenWeather, Amadeus, Gemini

## Repository Structure

```text
backend/
  app/                  FastAPI application, routers, schemas, models, services
  alembic/              Database migration environment and migration versions
  tests/                Backend pytest suite
  .env.example          Backend environment variable template
  requirements.txt      Backend Python dependencies

frontend/
  public/               Static frontend assets
  src/                  React application source code
  .env.example          Frontend environment variable template
  package.json          Frontend scripts and dependencies

docker-compose.yml      Optional local PostgreSQL/backend container setup
README.md               Project documentation
```


## Environment Variables

Real `.env` files are intentionally not included in Git. For local development, copy the example files and fill in your own values:

```powershell
Copy-Item backend/.env.example backend/.env
Copy-Item frontend/.env.example frontend/.env
```

Generate two independent values by running `python -c "import secrets; print(secrets.token_hex(32))"` twice. Save one as SECRET_KEY in backend/.env. For Docker, save the other as POSTGRES_PASSWORD in a .env file beside docker-compose.yml and use that password in your local DATABASE_URL. Keep both files private. Existing PostgreSQL volumes retain their original password.

New accounts start as ordinary users. An operator can grant admin access directly in the database after verifying the account owner's identity. Review existing admin accounts when upgrading.

Backend variables:

```env
DATABASE_URL=
SECRET_KEY=
ALGORITHM=
ACCESS_TOKEN_EXPIRE_MINUTES=
FRONTEND_URL=
GOOGLE_MAPS_API_KEY=
OPENWEATHER_API_KEY=
AMADEUS_API_KEY=
AMADEUS_API_SECRET=
AMADEUS_BASE_URL=
GEMINI_API_KEY=
GEMINI_MODEL=
```

Frontend variables:

```env
VITE_API_BASE_URL=
VITE_GOOGLE_MAPS_EMBED_API_KEY=
```

## Backend Setup

Run these commands from Windows PowerShell:

```powershell
cd backend
py -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload
```

The backend API runs at `http://localhost:8000` by default.

## Frontend Setup

Run these commands from Windows PowerShell in a second terminal:

```powershell
cd frontend
npm install
npm run dev
```

The Vite development server runs at `http://localhost:5173` by default.

## Testing

Run the backend test suite with:

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest
```

## Production Build

Build the frontend with:

```powershell
cd frontend
npm run build
```

The generated frontend build is written to `frontend/dist/`, which is excluded from Git.

## Optional PostgreSQL with Docker

If PostgreSQL is not running locally, start the database service with:

```powershell
docker compose up -d postgres
```

Use this backend connection string in `backend/.env`:

```env
DATABASE_URL=postgresql+psycopg://postgres:REPLACE_WITH_RANDOM_HEX@localhost:5432/viamora
```

To run PostgreSQL and the backend together in containers:

```powershell
docker compose up -d postgres backend
```

## Security Notes

Real `.env` files, API keys, database passwords, virtual environments, `node_modules`, and generated build/cache folders are intentionally excluded from Git. Keep `backend/.env.example` and `frontend/.env.example` in the repository so the setup remains reproducible without exposing secrets.

## Limitations

- Live provider integrations require valid API keys.
- Some advanced outputs are dynamically generated from provider data and current trip context.
- Full frontend browser automation is future work.
