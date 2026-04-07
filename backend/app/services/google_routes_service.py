import json
from decimal import Decimal
from urllib import error, request

from app.core.config import settings

ROUTE_FIELDS = "routes.distanceMeters,routes.duration"
DEFAULT_TRAVEL_MODE = "DRIVE"


def _has_api_key() -> bool:
    return bool(settings.google_maps_api_key)


def compute_route(origin: tuple[Decimal, Decimal], destination: tuple[Decimal, Decimal]) -> dict | None:
    if not _has_api_key():
        return None

    payload = {
        "origin": {
            "location": {
                "latLng": {
                    "latitude": float(origin[0]),
                    "longitude": float(origin[1]),
                }
            }
        },
        "destination": {
            "location": {
                "latLng": {
                    "latitude": float(destination[0]),
                    "longitude": float(destination[1]),
                }
            }
        },
        "travelMode": DEFAULT_TRAVEL_MODE,
    }

    req = request.Request(
        "https://routes.googleapis.com/directions/v2:computeRoutes",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "X-Goog-Api-Key": settings.google_maps_api_key or "",
            "X-Goog-FieldMask": ROUTE_FIELDS,
        },
        method="POST",
    )

    try:
        with request.urlopen(req, timeout=20) as response:
            return json.loads(response.read().decode("utf-8"))
    except (error.HTTPError, error.URLError):
        return None
