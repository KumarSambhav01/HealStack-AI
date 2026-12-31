import { API_URL } from "@/services/api";

/** Shown by pages that have nothing to show without the backend. */
export function Offline() {
  return (
    <p className="panel empty">
      Can&apos;t reach the backend at {API_URL}. Start it from the project
      folder: <code>python -m uvicorn backend.app.main:app --reload --reload-dir backend</code>
    </p>
  );
}
