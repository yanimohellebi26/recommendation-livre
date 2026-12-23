import axios from "axios";

const API_URL =
  import.meta.env.VITE_API_URL ||
  (import.meta.env.DEV ? "http://127.0.0.1:8000" : "https://bookbot-api.vercel.app");

export const DEFAULT_PROVIDER = import.meta.env.VITE_DEFAULT_PROVIDER || "auto";

/** Wakes the API while the visitor is typing and returns the engines it has: { provider: model }. */
export async function fetchEngines() {
  const response = await axios.get(`${API_URL}/health`, { timeout: 60000 });
  return response.data.models || {};
}

export async function recommend({ title, feeling, mode, provider }) {
  const response = await axios.post(
    `${API_URL}/chatbot/`,
    { title, feeling, mode, provider },
    { timeout: 75000 }
  );
  if (!response.data?.books) throw new Error("The API answered without books");
  return response.data;
}

export function explainError(error) {
  if (error.code === "ECONNABORTED") return "No answer after 75 seconds, so BookBot stopped waiting. Try again.";
  if (!error.response) return "BookBot's server can't be reached. Check your connection, then try again.";
  const { status, data } = error.response;
  const detail = typeof data?.detail === "string" ? data.detail : "";
  if (status === 429) return detail || "Too many requests in a minute. Wait a moment, then try again.";
  if (status === 503) return "The model isn't answering right now. Try again in a minute.";
  if (status === 502) return "The model's answer couldn't be read. Sending the same card again usually works.";
  if (status === 400 || status === 422) return detail || "The server refused this card. Shorten the sentence, then try again.";
  return "The server failed on this card. Try again in a minute.";
}
