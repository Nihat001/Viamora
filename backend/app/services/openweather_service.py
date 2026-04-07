import json
from urllib import error, parse, request

from app.core.config import settings

GEOCODE_URL = "https://api.openweathermap.org/geo/1.0/direct"
FORECAST_URL = "https://api.openweathermap.org/data/2.5/forecast"


def _has_api_key() -> bool:
    return bool(settings.openweather_api_key)


def _get_json(url: str, params: dict[str, str | int | float]) -> dict | list | None:
    if not _has_api_key():
        return None

    payload = {
        **params,
        "appid": settings.openweather_api_key or "",
    }
    target = f"{url}?{parse.urlencode(payload)}"
    req = request.Request(target, method="GET")

    try:
        with request.urlopen(req, timeout=20) as response:
            return json.loads(response.read().decode("utf-8"))
    except (error.HTTPError, error.URLError, TimeoutError, json.JSONDecodeError):
        return None


def geocode_location(query: str) -> dict | None:
    if not query.strip():
        return None

    response = _get_json(
        GEOCODE_URL,
        {
            "q": query.strip(),
            "limit": 1,
        },
    )
    if not isinstance(response, list) or not response:
        return None
    return response[0]


def get_forecast(lat: float, lon: float) -> dict | None:
    response = _get_json(
        FORECAST_URL,
        {
            "lat": lat,
            "lon": lon,
            "units": "metric",
        },
    )
    if not isinstance(response, dict):
        return None
    return response
