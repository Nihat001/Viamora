import client from "./client";

export async function searchPlaces({ q, type, destination, tripId } = {}) {
  const params = {};

  if (q) params.q = q;
  if (type) params.type = type;
  if (destination) params.destination = destination;
  if (tripId) params.trip_id = tripId;

  const { data } = await client.get("/places/search", { params });
  return data;
}

export async function fetchPlaceDetails(placeId) {
  const { data } = await client.get(`/places/${encodeURIComponent(placeId)}`);
  return data;
}

export async function fetchTripAttractions(tripId, { q, type } = {}) {
  const params = {};

  if (q) params.q = q;
  if (type) params.type = type;

  const { data } = await client.get(`/trips/${tripId}/attractions`, { params });
  return data;
}
