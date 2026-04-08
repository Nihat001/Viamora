import client from "./client";

export async function fetchReplanningPreview(tripId) {
  const { data } = await client.get(`/trips/${tripId}/replanning-preview`);
  return data;
}

export async function applyReplanningSuggestion(tripId, suggestionId) {
  const { data } = await client.post(`/trips/${tripId}/replanning-apply`, {
    suggestion_id: suggestionId,
  });
  return data;
}
