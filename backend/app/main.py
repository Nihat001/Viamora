from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.routers import admin, accommodations, auth, chat, health, itinerary_items, places, preferences, trips, users


@asynccontextmanager
async def lifespan(_: FastAPI):
    yield


app = FastAPI(
    title="Viamora API",
    description="Travel planning thesis backend with itinerary, recommendations, replanning, and accommodation support.",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_url],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(auth.router, prefix="/auth", tags=["auth"])
app.include_router(admin.router, prefix="/admin", tags=["admin"])
app.include_router(users.router, prefix="/users", tags=["users"])
app.include_router(preferences.router, prefix="/preferences", tags=["preferences"])
app.include_router(places.router, prefix="/places", tags=["places"])
app.include_router(accommodations.router, prefix="/accommodations", tags=["accommodations"])
app.include_router(chat.router, prefix="/chat", tags=["chat"])
app.include_router(trips.router, prefix="/trips", tags=["trips"])
app.include_router(itinerary_items.router, prefix="/itinerary-items", tags=["itinerary-items"])
