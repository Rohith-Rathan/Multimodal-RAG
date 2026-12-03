import { act, renderHook, waitFor } from "@testing-library/react";
import { useChat } from "../../src/state/useChat";
import { emptyChat, fileOf } from "../helpers";

let handler: (message: string, signal?: AbortSignal) => Promise<unknown>;
let fileHandler: (file: File, message: string | null) => Promise<unknown>;
vi.mock("../../src/api/chat", () => ({
  sendChat: (m: string, s?: AbortSignal) => handler(m, s),
  sendChatFile: (f: File, m: string | null) => fileHandler(f, m),
}));

beforeEach(() => {
  handler = async () => emptyChat({ answer: "ok" });
  fileHandler = async () => emptyChat();
});

test("adds a user message and a pending assistant message, then the response", async () => {
  const { result } = renderHook(() => useChat());
  act(() => result.current.send("Show me cats"));
  expect(result.current.messages.map((m) => m.role)).toEqual(["user", "assistant"]);
  expect(result.current.pending).toBe(true);
  await waitFor(() => expect(result.current.pending).toBe(false));
  expect(result.current.messages[1].response?.answer).toBe("ok");
});

test("ignores an empty send", () => {
  const { result } = renderHook(() => useChat());
  act(() => result.current.send("   "));
  expect(result.current.messages).toEqual([]);
});

test("a failed request yields an error entry and retry resends it", async () => {
  let calls = 0;
  handler = async () => {
    if (++calls === 1) throw new Error("Embedding service unavailable.");
    return emptyChat({ answer: "recovered" });
  };
  const { result } = renderHook(() => useChat());
  act(() => result.current.send("cats"));
  await waitFor(() => expect(result.current.messages[1].error).toBe("Embedding service unavailable."));
  act(() => result.current.retry(result.current.messages[1].id));
  await waitFor(() => expect(result.current.messages[1].response?.answer).toBe("recovered"));
  expect(result.current.messages[1].error).toBeUndefined();
});

test("sending again aborts the request still in flight", async () => {
  const signals: AbortSignal[] = [];
  handler = (_m, s) =>
    new Promise((resolve, reject) => {
      signals.push(s as AbortSignal);
      s?.addEventListener("abort", () => reject(new DOMException("aborted", "AbortError")));
      if (signals.length === 2) resolve(emptyChat({ answer: "second" }));
    });
  const { result } = renderHook(() => useChat());
  act(() => result.current.send("first"));
  act(() => result.current.send("second"));
  await waitFor(() => expect(result.current.messages[3].response?.answer).toBe("second"));
  expect(signals[0].aborted).toBe(true);
  expect(result.current.messages[1].error).toBe("Cancelled.");
});

test("a file send uses the file endpoint with an optional message", async () => {
  const seen: Array<[string, string | null]> = [];
  fileHandler = async (f, m) => {
    seen.push([f.name, m]);
    return emptyChat();
  };
  const { result } = renderHook(() => useChat());
  act(() => result.current.send("", fileOf("q.png", 10, "image/png")));
  await waitFor(() => expect(result.current.pending).toBe(false));
  expect(seen).toEqual([["q.png", null]]);
  expect(result.current.messages[0].attachment?.name).toBe("q.png");
});
