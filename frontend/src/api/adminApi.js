import client from "./client";

export async function fetchAdminOverview() {
  const { data } = await client.get("/admin/overview");
  return data;
}

export async function fetchAdminUsers() {
  const { data } = await client.get("/admin/users");
  return data;
}

export async function updateAdminUser(userId, payload) {
  const { data } = await client.put(`/admin/users/${userId}`, payload);
  return data;
}

export async function updateAdminUserPreferences(userId, payload) {
  const { data } = await client.put(`/admin/users/${userId}/preferences`, payload);
  return data;
}

export async function deleteAdminUser(userId) {
  await client.delete(`/admin/users/${userId}`);
}

export async function fetchAdminTrips() {
  const { data } = await client.get("/admin/trips");
  return data;
}

export async function updateAdminTrip(tripId, payload) {
  const { data } = await client.put(`/admin/trips/${tripId}`, payload);
  return data;
}

export async function deleteAdminTrip(tripId) {
  await client.delete(`/admin/trips/${tripId}`);
}

export async function fetchAdminItineraryItems() {
  const { data } = await client.get("/admin/itinerary-items");
  return data;
}

export async function updateAdminItineraryItem(itemId, payload) {
  const { data } = await client.put(`/admin/itinerary-items/${itemId}`, payload);
  return data;
}

export async function deleteAdminItineraryItem(itemId) {
  await client.delete(`/admin/itinerary-items/${itemId}`);
}

export async function fetchAdminChatSessions() {
  const { data } = await client.get("/admin/chat-sessions");
  return data;
}

export async function fetchAdminChatSession(sessionId) {
  const { data } = await client.get(`/admin/chat-sessions/${sessionId}`);
  return data;
}

export async function deleteAdminChatSession(sessionId) {
  await client.delete(`/admin/chat-sessions/${sessionId}`);
}
