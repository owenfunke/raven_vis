import type { RetrosynthesisRequest, RetrosynthesisResponse } from "./types";

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000";

export async function generateRetrosynthesis(
  payload: RetrosynthesisRequest
): Promise<RetrosynthesisResponse> {
  const response = await fetch(`${API_BASE}/api/retrosynthesis`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });

  if (!response.ok) {
    const body = (await response.json().catch(() => null)) as { detail?: string } | null;
    throw new Error(body?.detail ?? "Failed to generate retrosynthesis");
  }

  return (await response.json()) as RetrosynthesisResponse;
}
