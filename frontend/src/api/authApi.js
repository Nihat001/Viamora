import client from "./client";

export async function registerUser(payload) {
  const { data } = await client.post("/auth/register", payload);
  return data;
}

export async function loginUser(payload) {
  const { data } = await client.post("/auth/login", payload);
  return data;
}

export async function fetchCurrentUser() {
  const { data } = await client.get("/users/me");
  return data;
}
