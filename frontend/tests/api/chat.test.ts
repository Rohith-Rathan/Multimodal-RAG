import { ApiError } from "../../src/api/client";
import { sendChat, sendChatFile } from "../../src/api/chat";
import { searchFile, searchText } from "../../src/api/search";
import { fileOf } from "../helpers";

function reply(status: number, body: unknown) {
  const fetchMock = vi.fn().mockImplementation(async () => new Response(JSON.stringify(body), { status }));
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}
afterEach(() => vi.unstubAllGlobals());

test("text chat posts JSON and returns the typed response", async () => {
  const fetchMock = reply(200, { text_results: [], media_results: [], answer: "hi" });
  const r = await sendChat("Show me cats");
  expect(r.answer).toBe("hi");
  const [url, init] = fetchMock.mock.calls[0];
  expect(String(url)).toMatch(/\/api\/chat$/);
  expect(init.method).toBe("POST");
  expect(JSON.parse(init.body)).toEqual({ message: "Show me cats" });
});

test("file chat posts multipart with file and optional message", async () => {
  const fetchMock = reply(200, { text_results: [], media_results: [] });
  await sendChatFile(fileOf("q.png", 10), "what is this?");
  const [url, init] = fetchMock.mock.calls[0];
  expect(String(url)).toMatch(/\/api\/chat\/file$/);
  expect(init.body).toBeInstanceOf(FormData);
  expect((init.body as FormData).get("message")).toBe("what is this?");
  expect((init.body as FormData).get("file")).toBeInstanceOf(File);
  await sendChatFile(fileOf("q.png", 10), null);
  expect((fetchMock.mock.calls[1][1].body as FormData).has("message")).toBe(false);
});

test("search helpers use the search endpoints", async () => {
  const fetchMock = reply(200, { results: [] });
  await searchText("cats");
  await searchFile(fileOf("q.png", 10));
  expect(String(fetchMock.mock.calls[0][0])).toMatch(/\/api\/search$/);
  expect(String(fetchMock.mock.calls[1][0])).toMatch(/\/api\/search\/file$/);
});

test("API errors surface the server message", async () => {
  reply(502, { error: { code: "EMBEDDING_FAILED", message: "Embedding service unavailable." } });
  await expect(sendChat("x")).rejects.toMatchObject({ code: "EMBEDDING_FAILED", message: "Embedding service unavailable." });
  await expect(sendChat("x")).rejects.toBeInstanceOf(ApiError);
});
