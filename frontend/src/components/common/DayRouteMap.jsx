import { useMemo, useState } from "react";

import Button from "./Button";

const MAX_MIDDLE_WAYPOINTS = 6;

function hasUsableNumber(value) {
  return value !== null && value !== undefined && value !== "" && Number.isFinite(Number(value));
}

function hasUsableCoordinates(item) {
  if (!hasUsableNumber(item?.latitude) || !hasUsableNumber(item?.longitude)) {
    return false;
  }

  const latitude = Number(item.latitude);
  const longitude = Number(item.longitude);

  return latitude >= -90 && latitude <= 90 && longitude >= -180 && longitude <= 180;
}

function cleanValue(value) {
  return typeof value === "string" ? value.trim() : "";
}

function buildStopLabel(item) {
  return (
    cleanValue(item?.place_name) ||
    cleanValue(item?.title) ||
    cleanValue(item?.formatted_address) ||
    "Itinerary stop"
  );
}

function buildStopQuery(stop) {
  if (stop.latitude !== null && stop.longitude !== null) {
    return `${stop.latitude},${stop.longitude}`;
  }

  if (stop.placeId) {
    return `place_id:${stop.placeId}`;
  }

  return stop.address || stop.label;
}

function buildDirectionsText(stop) {
  if (stop.latitude !== null && stop.longitude !== null) {
    return `${stop.latitude},${stop.longitude}`;
  }

  return stop.address || stop.label;
}

function usesCoordinateQuery(stop) {
  return stop.latitude !== null && stop.longitude !== null;
}

function getDisplayStops(stops) {
  if (stops.length <= MAX_MIDDLE_WAYPOINTS + 2) {
    return stops;
  }

  return [
    stops[0],
    ...stops.slice(1, MAX_MIDDLE_WAYPOINTS + 1),
    stops[stops.length - 1],
  ];
}

export function getValidRouteStops(items = []) {
  return items
    .map((item, index) => {
      const hasCoordinates = hasUsableCoordinates(item);
      const address = cleanValue(item?.formatted_address);
      const placeId = cleanValue(item?.external_place_id);
      const label = buildStopLabel(item);
      const hasFallbackLocation = Boolean(address || cleanValue(item?.place_name));

      if (!hasCoordinates && !placeId && !hasFallbackLocation) {
        return null;
      }

      return {
        id: item?.id || `${label}-${index}`,
        label,
        address,
        placeId,
        latitude: hasCoordinates ? Number(item.latitude) : null,
        longitude: hasCoordinates ? Number(item.longitude) : null,
      };
    })
    .filter(Boolean);
}

export function buildGoogleMapsEmbedUrl(stops, apiKey) {
  const displayStops = getDisplayStops(stops);

  if (!apiKey || displayStops.length === 0) {
    return "";
  }

  if (displayStops.length === 1) {
    const params = new URLSearchParams({
      key: apiKey,
      q: buildStopQuery(displayStops[0]),
    });

    return `https://www.google.com/maps/embed/v1/place?${params.toString()}`;
  }

  const origin = displayStops[0];
  const destination = displayStops[displayStops.length - 1];
  const waypoints = displayStops.slice(1, -1).map(buildStopQuery);
  const params = new URLSearchParams({
    key: apiKey,
    origin: buildStopQuery(origin),
    destination: buildStopQuery(destination),
    mode: "walking",
  });

  if (waypoints.length) {
    params.set("waypoints", waypoints.join("|"));
  }

  return `https://www.google.com/maps/embed/v1/directions?${params.toString()}`;
}

export function buildGoogleMapsDirectionsUrl(stops) {
  const displayStops = getDisplayStops(stops);

  if (displayStops.length === 0) {
    return "";
  }

  if (displayStops.length === 1) {
    const stop = displayStops[0];
    const params = new URLSearchParams({
      api: "1",
      query: buildDirectionsText(stop),
    });

    if (stop.placeId && !usesCoordinateQuery(stop)) {
      params.set("query_place_id", stop.placeId);
    }

    return `https://www.google.com/maps/search/?${params.toString()}`;
  }

  const origin = displayStops[0];
  const destination = displayStops[displayStops.length - 1];
  const waypoints = displayStops.slice(1, -1);
  const params = new URLSearchParams({
    api: "1",
    origin: buildDirectionsText(origin),
    destination: buildDirectionsText(destination),
    travelmode: "walking",
  });

  if (origin.placeId && !usesCoordinateQuery(origin)) {
    params.set("origin_place_id", origin.placeId);
  }

  if (destination.placeId && !usesCoordinateQuery(destination)) {
    params.set("destination_place_id", destination.placeId);
  }

  if (waypoints.length) {
    params.set("waypoints", waypoints.map(buildDirectionsText).join("|"));

    const waypointPlaceIds = waypoints
      .map((stop) => (usesCoordinateQuery(stop) ? "" : stop.placeId))
      .filter(Boolean);

    if (waypointPlaceIds.length === waypoints.length) {
      params.set("waypoint_place_ids", waypointPlaceIds.join("|"));
    }
  }

  return `https://www.google.com/maps/dir/?${params.toString()}`;
}

function DayRouteMap({ items = [], dayLabel = "this day" }) {
  const [isExpanded, setIsExpanded] = useState(false);
  const stops = useMemo(() => getValidRouteStops(items), [items]);
  const embedApiKey = import.meta.env.VITE_GOOGLE_MAPS_EMBED_API_KEY;
  const embedUrl = useMemo(
    () => buildGoogleMapsEmbedUrl(stops, embedApiKey),
    [embedApiKey, stops],
  );
  const externalUrl = useMemo(() => buildGoogleMapsDirectionsUrl(stops), [stops]);
  const isLimited = stops.length > getDisplayStops(stops).length;
  const routeTitle =
    stops.length >= 2 ? `Route preview for ${dayLabel}` : `Map preview for ${dayLabel}`;

  return (
    <section className="day-route-map">
      <div className="day-route-map-header">
        <div>
          <span className="eyebrow">Route map</span>
          <p className="muted-text">
            {stops.length >= 2
              ? `${stops.length} mapped stop${stops.length === 1 ? "" : "s"} in itinerary order`
              : "Compact map preview for this day"}
          </p>
        </div>
        <Button
          type="button"
          variant="secondary"
          className="map-toggle-button"
          onClick={() => setIsExpanded((value) => !value)}
          aria-expanded={isExpanded}
        >
          {isExpanded ? "Hide route map" : "Show route map"}
        </Button>
      </div>

      {isExpanded ? (
        <div className="day-route-map-panel">
          {stops.length === 0 ? (
            <p className="muted-text">Add real places to this day to preview the route.</p>
          ) : (
            <>
              {stops.length === 1 ? (
                <p className="muted-text">Add one more place to preview a route.</p>
              ) : null}

              {embedUrl ? (
                <iframe
                  className="day-route-map-frame"
                  title={routeTitle}
                  src={embedUrl}
                  loading="lazy"
                  referrerPolicy="no-referrer-when-downgrade"
                  allowFullScreen
                />
              ) : (
                <div className="day-route-map-empty">
                  <p>
                    Add a Google Maps Embed API key to show the preview here. You can still open
                    this day in Google Maps.
                  </p>
                </div>
              )}

              {isLimited ? (
                <p className="muted-text route-map-note">Showing main stops for this day.</p>
              ) : null}

              {externalUrl ? (
                <a
                  className="button button-secondary route-map-link"
                  href={externalUrl}
                  target="_blank"
                  rel="noreferrer"
                  title={`Open ${dayLabel} in Google Maps`}
                >
                  Open in Google Maps
                </a>
              ) : null}
            </>
          )}
        </div>
      ) : null}
    </section>
  );
}

export default DayRouteMap;
