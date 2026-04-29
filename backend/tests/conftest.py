from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.database import Base, get_db
from app.main import app
from app.models import User
from app.schemas.weather import TripWeatherResponse


@pytest.fixture()
def client(tmp_path, monkeypatch) -> Generator[TestClient, None, None]:
    database_url = f"sqlite:///{tmp_path / 'viamora_test.db'}"
    engine = create_engine(database_url, connect_args={"check_same_thread": False})
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    def fake_weather_bundle(trip):
        from app.services.weather_service import TripWeatherBundle

        return TripWeatherBundle(
            response=TripWeatherResponse(
                trip_id=trip.id,
                destination_city=trip.destination_city,
                forecast_source="test",
                coverage_note="Weather provider mocked for backend tests.",
                day_summaries=[],
            ),
            entries_by_date={},
        )

    monkeypatch.setattr("app.services.trip_service.build_trip_weather_bundle", fake_weather_bundle)

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        test_client.testing_session_local = TestingSessionLocal
        yield test_client
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)


def register_user(client: TestClient, email: str = "traveler@example.com", password: str = "Secret123!"):
    response = client.post(
        "/auth/register",
        json={"email": email, "full_name": "Test Traveler", "password": password},
    )
    assert response.status_code == 201, response.text
    return response.json()


def login_user(client: TestClient, email: str = "traveler@example.com", password: str = "Secret123!") -> str:
    response = client.post("/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.text
    token = response.json()["access_token"]
    assert token
    return token


def auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def make_user(client: TestClient, email: str, password: str = "Secret123!", *, admin: bool = False) -> str:
    register_user(client, email=email, password=password)
    if admin:
        SessionLocal = client.testing_session_local
        with SessionLocal() as db:
            user = db.query(User).filter(User.email == email.lower()).one()
            user.is_admin = True
            db.commit()
    return login_user(client, email=email, password=password)


def make_trip(client: TestClient, token: str) -> dict:
    response = client.post(
        "/trips",
        headers=auth_headers(token),
        json={
            "title": "Budapest spring break",
            "destination_city": "Budapest",
            "start_date": "2026-05-01",
            "end_date": "2026-05-03",
            "total_budget": "500.00",
            "status": "draft",
        },
    )
    assert response.status_code == 201, response.text
    return response.json()
