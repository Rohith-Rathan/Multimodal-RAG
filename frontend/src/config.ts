const raw = (import.meta.env.VITE_API_BASE_URL as string | undefined) ?? "http://localhost:8000";

/** Backend base URL (the only configuration exposed to the browser). */
export const API_BASE_URL = raw.replace(/\/+$/, "");
