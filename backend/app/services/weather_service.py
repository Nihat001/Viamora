from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from decimal import Decimal

from app.models.itinerary import ItineraryItem, TripDay
from app.models.trip import Trip
from app.schemas.weather import DayWeatherSummaryResponse, ItemWeatherContextResponse, TripWeatherResponse
from app.services.openweather_service import geocode_location, get_forecast

FORECAST_SOURCE = "openweather"
OUTDOOR_ITEM_TYPES = {"sightseeing", "activity"}
OUTDOOR_PLACE_TYPES = {
    "amusement_park",
    "beach",
    "campground",
    "hiking_area",
    "park",
    "rv_park",
    "tourist_attraction",
    "zoo",
}
INDOOR_PLACE_TYPES = {
    "art_gallery",
    "aquarium",
    "cafe",
    "library",
    "movie_theater",
    "museum",
    "restaurant",
    "shopping_mall",
}


@dataclass(slots=True)
class NormalizedForecastEntry:
    local_datetime: datetime
    summary: str | None
    temperature_celsius: Decimal | None
    min_temperature_celsius: Decimal | None
    max_temperature_celsius: Decimal | None
    precipitation_probability: Decimal | None
    rain_mm: Decimal | None
    wind_speed_mps: Decimal | None
    condition_group: str | None


@dataclass(slots=True)
class TripWeatherBundle:
    response: TripWeatherResponse
    entries_by_date: dict[date, list[NormalizedForecastEntry]]


def _to_decimal(value) -> Decimal | None:
    if value is None:
        return None
    return Decimal(str(value))


def _round_decimal(value: Decimal | None, places: str = "0.1") -> Decimal | None:
    if value is None:
        return None
    return value.quantize(Decimal(places))


def _normalized_local_datetime(timestamp: int, timezone_offset_seconds: int) -> datetime:
    utc_dt = datetime.utcfromtimestamp(timestamp)
    return utc_dt + timedelta(seconds=timezone_offset_seconds)


def _normalize_forecast_entries(forecast_payload: dict) -> list[NormalizedForecastEntry]:
    timezone_offset_seconds = int(((forecast_payload.get("city") or {}).get("timezone")) or 0)
    normalized: list[NormalizedForecastEntry] = []

    for entry in forecast_payload.get("list", []):
        weather_list = entry.get("weather") or []
        first_weather = weather_list[0] if weather_list else {}
        main = entry.get("main") or {}
        rain = entry.get("rain") or {}
        wind = entry.get("wind") or {}

        normalized.append(
            NormalizedForecastEntry(
                local_datetime=_normalized_local_datetime(int(entry.get("dt", 0)), timezone_offset_seconds),
                summary=first_weather.get("description") or first_weather.get("main"),
                temperature_celsius=_to_decimal(main.get("temp")),
                min_temperature_celsius=_to_decimal(main.get("temp_min")),
                max_temperature_celsius=_to_decimal(main.get("temp_max")),
                precipitation_probability=_to_decimal(entry.get("pop")),
                rain_mm=_to_decimal(rain.get("3h") or rain.get("1h")),
                wind_speed_mps=_to_decimal(wind.get("speed")),
                condition_group=first_weather.get("main"),
            )
        )

    return normalized


def _warning_from_conditions(
    *,
    max_temp: Decimal | None,
    max_precipitation_probability: Decimal | None,
    rain_expected: bool,
    condition_groups: set[str],
    max_wind_speed: Decimal | None,
) -> tuple[str | None, str | None]:
    if "Thunderstorm" in condition_groups:
        return "warning", "Thunderstorm risk may disrupt outdoor plans."
    if max_wind_speed is not None and max_wind_speed >= Decimal("14"):
        return "warning", "Strong wind is expected. Outdoor activities may be affected."
    if max_temp is not None and max_temp >= Decimal("36"):
        return "warning", "Very high temperatures are expected."
    if rain_expected or (max_precipitation_probability is not None and max_precipitation_probability >= Decimal("0.55")):
        return "caution", "Rain is likely during this day."
    if max_wind_speed is not None and max_wind_speed >= Decimal("10"):
        return "caution", "Windy conditions may affect outdoor activities."
    if max_temp is not None and max_temp >= Decimal("31"):
        return "caution", "Warm conditions may require hydration and shade breaks."
    return "suitable", None


def _build_day_summary(day_date: date, entries: list[NormalizedForecastEntry]) -> DayWeatherSummaryResponse:
    if not entries:
        return DayWeatherSummaryResponse(
            date=day_date,
            forecast_available=False,
            warning_text="Forecast unavailable for this date.",
        )

    temperatures = [entry.temperature_celsius for entry in entries if entry.temperature_celsius is not None]
    min_temperatures = [entry.min_temperature_celsius for entry in entries if entry.min_temperature_celsius is not None]
    max_temperatures = [entry.max_temperature_celsius for entry in entries if entry.max_temperature_celsius is not None]
    precipitation_probabilities = [
        entry.precipitation_probability for entry in entries if entry.precipitation_probability is not None
    ]
    summaries = [entry.summary for entry in entries if entry.summary]
    condition_groups = {entry.condition_group for entry in entries if entry.condition_group}
    rain_expected = any(
        (entry.rain_mm is not None and entry.rain_mm > Decimal("0"))
        or (entry.precipitation_probability is not None and entry.precipitation_probability >= Decimal("0.35"))
        or entry.condition_group in {"Rain", "Thunderstorm", "Snow"}
        for entry in entries
    )
    max_wind_speed = max((entry.wind_speed_mps for entry in entries if entry.wind_speed_mps is not None), default=None)
    min_temp = min(min_temperatures) if min_temperatures else None
    max_temp = max(max_temperatures) if max_temperatures else None
    avg_temp = (
        sum(temperatures, Decimal("0")) / Decimal(len(temperatures))
        if temperatures
        else None
    )
    max_precipitation_probability = max(precipitation_probabilities) if precipitation_probabilities else None
    suitability_label, warning_text = _warning_from_conditions(
        max_temp=max_temp,
        max_precipitation_probability=max_precipitation_probability,
        rain_expected=rain_expected,
        condition_groups=condition_groups,
        max_wind_speed=max_wind_speed,
    )

    summary_text = summaries[0] if summaries else None

    return DayWeatherSummaryResponse(
        date=day_date,
        forecast_available=True,
        weather_summary=summary_text,
        temperature_celsius=_round_decimal(avg_temp),
        min_temperature_celsius=_round_decimal(min_temp),
        max_temperature_celsius=_round_decimal(max_temp),
        precipitation_probability=_round_decimal(max_precipitation_probability),
        rain_expected=rain_expected,
        suitability_label=suitability_label,
        warning_text=warning_text,
    )


def _build_unavailable_response(trip: Trip, coverage_note: str | None = None) -> TripWeatherResponse:
    day_summaries = [
        DayWeatherSummaryResponse(
            date=trip_day.date,
            forecast_available=False,
            warning_text="Forecast unavailable for this date.",
        )
        for trip_day in trip.trip_days
    ]
    return TripWeatherResponse(
        trip_id=trip.id,
        destination_city=trip.destination_city,
        forecast_source=FORECAST_SOURCE,
        coverage_note=coverage_note,
        day_summaries=day_summaries,
    )


def build_trip_weather_bundle(trip: Trip) -> TripWeatherBundle:
    location = geocode_location(trip.destination_city)
    if not location or location.get("lat") is None or location.get("lon") is None:
        response = _build_unavailable_response(
            trip,
            coverage_note="Weather lookup is unavailable right now for this destination.",
        )
        return TripWeatherBundle(response=response, entries_by_date={})

    forecast = get_forecast(float(location["lat"]), float(location["lon"]))
    if not forecast:
        response = _build_unavailable_response(
            trip,
            coverage_note="Weather forecast could not be retrieved from OpenWeather.",
        )
        return TripWeatherBundle(response=response, entries_by_date={})

    normalized_entries = _normalize_forecast_entries(forecast)
    entries_by_date: dict[date, list[NormalizedForecastEntry]] = {}
    for entry in normalized_entries:
        entries_by_date.setdefault(entry.local_datetime.date(), []).append(entry)

    first_forecast_date = min(entries_by_date) if entries_by_date else None
    last_forecast_date = max(entries_by_date) if entries_by_date else None

    coverage_note = None
    if first_forecast_date and last_forecast_date:
        coverage_note = (
            f"Forecast coverage currently runs from {first_forecast_date} to {last_forecast_date}. "
            f"OpenWeather 5-day forecast data may not cover every trip day."
        )

    day_summaries = [_build_day_summary(day.date, entries_by_date.get(day.date, [])) for day in trip.trip_days]

    response = TripWeatherResponse(
        trip_id=trip.id,
        destination_city=trip.destination_city,
        location_name=location.get("name"),
        latitude=_to_decimal(location.get("lat")),
        longitude=_to_decimal(location.get("lon")),
        forecast_source=FORECAST_SOURCE,
        coverage_note=coverage_note,
        day_summaries=day_summaries,
    )

    return TripWeatherBundle(response=response, entries_by_date=entries_by_date)


def _is_weather_sensitive(item: ItineraryItem) -> bool:
    if (item.item_type or "").strip().lower() in OUTDOOR_ITEM_TYPES:
        return True

    type_values = {(item.primary_type or "").strip().lower()}
    type_values.update(type_value.strip().lower() for type_value in (item.place_types or []) if type_value)
    type_values.discard("")

    if type_values & OUTDOOR_PLACE_TYPES:
        return True
    if type_values & INDOOR_PLACE_TYPES:
        return False

    title_and_notes = " ".join(filter(None, [item.title, item.notes, item.place_name])).lower()
    outdoor_keywords = ("walk", "hike", "park", "garden", "tour", "outdoor", "beach", "viewpoint")
    return any(keyword in title_and_notes for keyword in outdoor_keywords)


def _nearest_forecast_entry(
    entries: list[NormalizedForecastEntry],
    trip_day: TripDay,
    item: ItineraryItem,
) -> NormalizedForecastEntry | None:
    if not entries:
        return None

    target_time = item.start_time or time(hour=12)
    target_datetime = datetime.combine(trip_day.date, target_time)
    return min(entries, key=lambda entry: abs(entry.local_datetime - target_datetime))


def build_item_weather_context(
    trip_day: TripDay,
    item: ItineraryItem,
    day_summary: DayWeatherSummaryResponse | None,
    entries: list[NormalizedForecastEntry],
) -> ItemWeatherContextResponse | None:
    if day_summary is None or not day_summary.forecast_available:
        return None

    weather_sensitive = _is_weather_sensitive(item)
    selected_entry = _nearest_forecast_entry(entries, trip_day, item)
    temperature = selected_entry.temperature_celsius if selected_entry else day_summary.temperature_celsius
    weather_summary = selected_entry.summary if selected_entry else day_summary.weather_summary
    warning_text = None
    suitability_label = "suitable"

    if weather_sensitive:
        suitability_label = day_summary.suitability_label or "suitable"
        warning_text = day_summary.warning_text
        if day_summary.suitability_label == "caution" and not warning_text:
            warning_text = "Weather may affect this outdoor plan."
        if day_summary.suitability_label == "warning" and not warning_text:
            warning_text = "Weather conditions may strongly affect this outdoor plan."

    return ItemWeatherContextResponse(
        forecast_time=selected_entry.local_datetime if selected_entry else None,
        weather_summary=weather_summary,
        temperature_celsius=_round_decimal(temperature),
        suitability_label=suitability_label,
        warning_text=warning_text,
        weather_sensitive=weather_sensitive,
    )
