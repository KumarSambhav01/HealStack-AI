import "server-only";

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000";

const NOT_SET_UP =
  "Healing is not set up yet. Run python scripts/create_healing_key.py in the project folder, then restart the backend and the frontend.";

/**
 * Sends a healing request to the backend with the secret key.
 * This runs on the Next.js server, so the key never reaches the browser.
 */
export async function forwardToHealing(request: Request, path: string) {
  // Refuse requests that another website makes through this browser.
  const origin = request.headers.get("origin");
  if (!origin || !URL.canParse(origin) || new URL(origin).host !== request.headers.get("host")) {
    return Response.json({ detail: "Not allowed from another website" }, { status: 403 });
  }

  const key = process.env.HEALING_API_KEY;
  if (!key) return Response.json({ detail: NOT_SET_UP }, { status: 503 });

  try {
    const response = await fetch(`${API_URL}/api/v1/healing${path}`, {
      method: request.method,
      headers: { "Content-Type": "application/json", "X-API-Key": key },
      body: await request.text(),
      cache: "no-store",
    });
    return new Response(response.body, {
      status: response.status,
      headers: { "Content-Type": "application/json" },
    });
  } catch {
    return Response.json({ detail: "Can't reach the backend. Check that it is running." }, { status: 502 });
  }
}
