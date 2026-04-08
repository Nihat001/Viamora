import json
from datetime import datetime, timedelta, timezone
from urllib import error, parse, request

from fastapi import HTTPException, status

from app.core.config import settings

_TOKEN_CACHE: dict[str, str | datetime | None] = {"token": None, "expires_at": None}


def is_amadeus_configured() -> bool:
    return bool(settings.amadeus_api_key and settings.amadeus_api_secret)


def _ensure_credentials() -> tuple[str, str]:
    if not is_amadeus_configured():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Amadeus accommodation integration is not configured.",
        )
    return settings.amadeus_api_key or "", settings.amadeus_api_secret or ""


def _get_access_token() -> str:
    token = _TOKEN_CACHE.get("token")
    expires_at = _TOKEN_CACHE.get("expires_at")
    if token and isinstance(expires_at, datetime) and datetime.now(timezone.utc) < expires_at:
        return token

    api_key, api_secret = _ensure_credentials()
    body = parse.urlencode(
        {
            "grant_type": "client_credentials",
            "client_id": api_key,
            "client_secret": api_secret,
        }
    ).encode("utf-8")
    req = request.Request(
        f"{settings.amadeus_base_url.rstrip('/')}/v1/security/oauth2/token",
        data=body,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        method="POST",
    )

    try:
        with request.urlopen(req, timeout=20) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="ignore")
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Amadeus token request failed: {detail or exc.reason}",
        ) from exc
    except error.URLError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Unable to reach the accommodation provider.",
        ) from exc

    access_token = payload.get("access_token")
    expires_in = int(payload.get("expires_in", 1800))
    if not access_token:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Accommodation provider did not return an access token.",
        )

    _TOKEN_CACHE["token"] = access_token
    _TOKEN_CACHE["expires_at"] = datetime.now(timezone.utc) + timedelta(seconds=max(expires_in - 60, 60))
    return access_token


def _make_request(path: str, *, params: dict[str, str] | None = None) -> dict:
    token = _get_access_token()
    query_string = f"?{parse.urlencode(params)}" if params else ""
    url = f"{settings.amadeus_base_url.rstrip('/')}{path}{query_string}"
    req = request.Request(
        url,
        headers={"Authorization": f"Bearer {token}"},
        method="GET",
    )

    try:
        with request.urlopen(req, timeout=20) as response:
            return json.loads(response.read().decode("utf-8"))
    except error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="ignore")
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Accommodation provider error: {detail or exc.reason}",
        ) from exc
    except error.URLError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Unable to reach the accommodation provider.",
        ) from exc


def resolve_city_code(destination_city: str) -> str:
    response = _make_request(
        "/v1/reference-data/locations",
        params={
            "subType": "CITY",
            "keyword": destination_city,
            "page[limit]": "1",
        },
    )
    data = response.get("data") or []
    city = data[0] if data else None
    city_code = (city or {}).get("iataCode")
    if not city_code:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No accommodation search city code found for {destination_city}.",
        )
    return city_code


def search_hotel_offers(
    destination_city: str,
    *,
    check_in_date: str,
    check_out_date: str,
    limit: int = 8,
) -> list[dict]:
    city_code = resolve_city_code(destination_city)
    hotels_response = _make_request(
        "/v1/reference-data/locations/hotels/by-city",
        params={
            "cityCode": city_code,
            "radius": "8",
            "radiusUnit": "KM",
            "hotelSource": "ALL",
        },
    )
    hotel_entries = hotels_response.get("data") or []
    hotel_ids = [
        (entry.get("hotelId") or "").strip()
        for entry in hotel_entries
        if entry.get("hotelId")
    ][:limit]
    if not hotel_ids:
        return []

    offers_response = _make_request(
        "/v3/shopping/hotel-offers",
        params={
            "hotelIds": ",".join(hotel_ids),
            "checkInDate": check_in_date,
            "checkOutDate": check_out_date,
            "adults": "1",
            "roomQuantity": "1",
            "bestRateOnly": "true",
        },
    )
    return offers_response.get("data") or []


def get_hotel_offer_details(
    hotel_id: str,
    *,
    check_in_date: str,
    check_out_date: str,
) -> dict:
    response = _make_request(
        "/v3/shopping/hotel-offers/by-hotel",
        params={
            "hotelId": hotel_id,
            "checkInDate": check_in_date,
            "checkOutDate": check_out_date,
            "adults": "1",
            "roomQuantity": "1",
        },
    )
    data = response.get("data") or []
    if not data:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Accommodation details not found.",
        )
    return data[0]
