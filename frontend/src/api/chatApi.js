import client from "./client";

export async function createChatSession(payload) {
  const { data } = await client.post("/chat/sessions", payload);
  return data;
}

export async function fetchChatSession(sessionId) {
  const { data } = await client.get(`/chat/sessions/${sessionId}`);
  return data;
}

export async function sendChatMessage(sessionId, content) {
  const { data } = await client.post(`/chat/sessions/${sessionId}/messages`, {
    content,
  });
  return data;
}
