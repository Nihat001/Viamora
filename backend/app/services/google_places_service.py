import json
from urllib import error, parse, request

from fastapi import HTTPException, status

from app.core.config import settings

SEARCH_FIELDS = ",".join(
    [
        "places.id",
        "places.displayName",
        "places.formattedAddress",
        "places.location",
        "places.types",
        "places.primaryType",
        "places.rating",
    ]
)

DETAIL_FIELDS = ",".join(
    [
        "id",
        "displayName",
        "formattedAddress",
        "location",
        "types",
        "primaryType",
        "rating",
        "googleMapsUri",
        "websiteUri",
        "editorialSummary",
        "regularOpeningHours",
    ]
)


def _ensure_api_key() -> str:
    if not settings.google_maps_api_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Google Maps integration is not configured.",
        )
    return settings.google_maps_api_key


def _make_request(url: str, *, method: str = "GET", body: dict | None = None, field_mask: str):
    api_key = _ensure_api_key()
    payload = json.dumps(body).encode("utf-8") if body is not None else None
    headers = {
        "Content-Type": "application/json",
        "X-Goog-Api-Key": api_key,
        "X-Goog-FieldMask": field_mask,
    }
    req = request.Request(url, data=payload, headers=headers, method=method)

    try:
        with request.urlopen(req, timeout=20) as response:
            return json.loads(response.read().decode("utf-8"))
    except error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="ignore")
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Places provider error: {detail or exc.reason}",
        ) from exc
    except error.URLError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Unable to reach the places provider.",
        ) from exc


def search_text(text_query: str, max_results: int = 10) -> dict:
    body = {
        "textQuery": text_query,
        "maxResultCount": max_results,
    }
    return _make_request(
        "https://places.googleapis.com/v1/places:searchText",
        method="POST",
        body=body,
        field_mask=SEARCH_FIELDS,
    )


def get_place_details(external_place_id: str) -> dict:
    encoded_id = parse.quote(external_place_id, safe="")
    url = f"https://places.googleapis.com/v1/places/{encoded_id}"
    return _make_request(url, field_mask=DETAIL_FIELDS)
