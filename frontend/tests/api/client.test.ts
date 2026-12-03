import { afterEach, expect, test, vi } from "vitest";
import { ApiError, NetworkError, request } from "../../src/api/client";

afterEach(() => vi.restoreAllMocks());

test("returns parsed JSON on success", async () => {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(JSON.stringify({ status: "ok" }), { status: 200 })));
  await expect(request<{ status: string }>("/api/health")).resolves.toEqual({ status: "ok" });
});

test("parses the error envelope into ApiError", async () => {
  const body = { error: { code: "FILE_TOO_LARGE", message: "Too big", details: { max_bytes: 5 } } };
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(JSON.stringify(body), { status: 413 })));
  const err = (await request("/api/files", { form: new FormData() }).catch((e: unknown) => e)) as ApiError;
  expect(err).toBeInstanceOf(ApiError);
  expect(err.code).toBe("FILE_TOO_LARGE");
  expect(err.status).toBe(413);
  expect(err.message).toBe("Too big");
});

test("non-envelope error body becomes a generic ApiError", async () => {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response("<html>bad gateway</html>", { status: 502 })));
  const err = (await request("/api/chat", { json: { message: "hi" } }).catch((e: unknown) => e)) as ApiError;
  expect(err).toBeInstanceOf(ApiError);
  expect(err.code).toBe("HTTP_ERROR");
});

test("network failure becomes NetworkError", async () => {
  vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));
  await expect(request("/api/health")).rejects.toBeInstanceOf(NetworkError);
});

test("abort is propagated, not converted", async () => {
  const abort = new DOMException("aborted", "AbortError");
  vi.stubGlobal("fetch", vi.fn().mockRejectedValue(abort));
  await expect(request("/api/health")).rejects.toBe(abort);
});

test("sends JSON with content type", async () => {
  const fetchMock = vi.fn().mockResolvedValue(new Response("{}", { status: 200 }));
  vi.stubGlobal("fetch", fetchMock);
  await request("/api/chat", { json: { message: "hi" } });
  const init = fetchMock.mock.calls[0][1] as RequestInit;
  expect(init.method).toBe("POST");
  expect((init.headers as Record<string, string>)["Content-Type"]).toBe("application/json");
});
