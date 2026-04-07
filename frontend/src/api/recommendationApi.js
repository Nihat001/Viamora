import client from "./client";

export async function fetchTripRecommendations(tripId, { category, day, limit } = {}) {
  const params = {};

  if (category) params.category = category;
  if (day) params.day = day;
  if (limit) params.limit = limit;

  const { data } = await client.get(`/trips/${tripId}/recommendations`, { params });
  return data;
}
