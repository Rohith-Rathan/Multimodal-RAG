import { API_BASE_URL } from "../config";
import type { ErrorBody } from "./types";

/** Error returned by the API using the standard error envelope. */
export class ApiError extends Error {
  readonly code: string;
  readonly status: number;
  readonly details?: Record<string, unknown>;

  constructor(status: number, body: ErrorBody) {
    super(body.message);
    this.name = "ApiError";
    this.status = status;
    this.code = body.code;
    this.details = body.details;
  }
}

/** The request never produced an HTTP response (offline, DNS, CORS, abort). */
export class NetworkError extends Error {
  constructor(message = "Cannot reach the server. Check your connection and try again.") {
    super(message);
    this.name = "NetworkError";
  }
}

export interface RequestOptions {
  method?: "GET" | "POST";
  json?: unknown;
  form?: FormData;
  signal?: AbortSignal;
}

export async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const init: RequestInit = { method: options.method ?? "GET", signal: options.signal };
  if (options.json !== undefined) {
    init.headers = { "Content-Type": "application/json" };
    init.body = JSON.stringify(options.json);
    init.method = options.method ?? "POST";
  } else if (options.form) {
    init.body = options.form;
    init.method = options.method ?? "POST";
  }

  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, init);
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") throw error;
    throw new NetworkError();
  }

  if (!response.ok) {
    let body: ErrorBody = { code: "HTTP_ERROR", message: `Request failed (${response.status}).` };
    try {
      const parsed = (await response.json()) as { error?: ErrorBody };
      if (parsed.error?.code && parsed.error.message) body = parsed.error;
    } catch {
      /* keep generic body */
    }
    throw new ApiError(response.status, body);
  }
  return (await response.json()) as T;
}
