import client from "./client";

export async function fetchPreferences() {
  const { data } = await client.get("/preferences/me");
  return data;
}

export async function updatePreferences(payload) {
  const { data } = await client.put("/preferences/me", payload);
  return data;
}
