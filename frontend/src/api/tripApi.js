import client from "./client";

export async function fetchTrips() {
  const { data } = await client.get("/trips");
  return data;
}

export async function fetchTrip(tripId) {
  const { data } = await client.get(`/trips/${tripId}`);
  return data;
}

export async function fetchTripWeather(tripId) {
  const { data } = await client.get(`/trips/${tripId}/weather`);
  return data;
}

export async function reorderTripDayItems(tripId, tripDayId, itemIds) {
  const { data } = await client.put(`/trips/${tripId}/days/${tripDayId}/reorder`, {
    item_ids: itemIds,
  });
  return data;
}

export async function createTrip(payload) {
  const { data } = await client.post("/trips", payload);
  return data;
}

export async function updateTrip(tripId, payload) {
  const { data } = await client.put(`/trips/${tripId}`, payload);
  return data;
}

export async function deleteTrip(tripId) {
  await client.delete(`/trips/${tripId}`);
}
