import client from "./client";

export async function createItineraryItem(tripId, tripDayId, payload) {
  const { data } = await client.post(`/trips/${tripId}/days/${tripDayId}/items`, payload);
  return data;
}

export async function fetchDayItems(tripId, tripDayId) {
  const { data } = await client.get(`/trips/${tripId}/days/${tripDayId}/items`);
  return data;
}

export async function fetchItineraryItem(itemId) {
  const { data } = await client.get(`/itinerary-items/${itemId}`);
  return data;
}

export async function updateItineraryItem(itemId, payload) {
  const { data } = await client.put(`/itinerary-items/${itemId}`, payload);
  return data;
}

export async function attachPlaceToItineraryItem(itemId, externalPlaceId) {
  const { data } = await client.post(`/itinerary-items/${itemId}/place`, {
    external_place_id: externalPlaceId,
  });
  return data;
}

export async function clearPlaceFromItineraryItem(itemId) {
  const { data } = await client.delete(`/itinerary-items/${itemId}/place`);
  return data;
}

export async function deleteItineraryItem(itemId) {
  await client.delete(`/itinerary-items/${itemId}`);
}
