// Client for the backend's POST /ask, which streams Server-Sent Events.
// EventSource only supports GET, so this reads the response body directly.

export type Source = { title: string; url: string };
export type Citation = { title: string; url: string; quote: string };
export type Final = { text: string; citations: Citation[]; cost_usd: number; refused: boolean };

export type AskHandlers = {
  onSources: (sources: Source[]) => void;
  onDelta: (text: string) => void;
  onFinal: (final: Final) => void;
  onError: (message: string) => void;
};

export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000";

export async function askQuestion(
  question: string,
  handlers: AskHandlers,
  signal?: AbortSignal,
  turnstileToken?: string | null,
) {
  let response: Response;
  try {
    response = await fetch(`${API_URL}/ask`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question, turnstile_token: turnstileToken ?? null }),
      signal,
    });
  } catch {
    if (!signal?.aborted) handlers.onError("Couldn't reach the server. Check your connection and try again.");
    return;
  }

  if (!response.ok || !response.body) {
    // 429 (rate limits), 403 (bot check), 503 (busy / daily budget) carry a readable message in `detail`.
    const detail = await response.json().then((b) => b?.detail).catch(() => null);
    handlers.onError(
      typeof detail === "string" ? detail
        : response.status === 422 ? "Questions must be between 5 and 500 characters."
        : "Something went wrong. Please try again.",
    );
    return;
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    // Events are separated by a blank line: "event: name\ndata: {...}\n\n"
    let boundary: number;
    while ((boundary = buffer.indexOf("\n\n")) !== -1) {
      const raw = buffer.slice(0, boundary);
      buffer = buffer.slice(boundary + 2);
      const event = raw.match(/^event: (.*)$/m)?.[1];
      const data = raw.match(/^data: (.*)$/m)?.[1];
      if (!event || !data) continue;
      const payload = JSON.parse(data);
      if (event === "sources") handlers.onSources(payload.sources);
      else if (event === "delta") handlers.onDelta(payload.text);
      else if (event === "final") handlers.onFinal(payload);
      else if (event === "error") handlers.onError(payload.message);
    }
  }
}
