import client from "./client";

export async function fetchTripAccommodations(tripId, params = {}) {
  const { data } = await client.get(`/trips/${tripId}/accommodations`, { params });
  return data;
}

export async function fetchAccommodationDetails(accommodationId, tripId) {
  const { data } = await client.get(`/accommodations/${accommodationId}`, {
    params: { trip_id: tripId },
  });
  return data;
}

export async function selectTripAccommodation(tripId, accommodationId) {
  const { data } = await client.post(`/trips/${tripId}/accommodation`, {
    accommodation_id: accommodationId,
  });
  return data;
}

export async function clearTripAccommodation(tripId) {
  const { data } = await client.delete(`/trips/${tripId}/accommodation`);
  return data;
}
