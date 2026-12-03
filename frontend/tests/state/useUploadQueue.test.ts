import { act, renderHook, waitFor } from "@testing-library/react";
import { MAX_PARALLEL, PROCESSING_AFTER_MS, useUploadQueue } from "../../src/state/useUploadQueue";
import { fileOf, record } from "../helpers";

interface Deferred {
  name: string;
  resolve: () => void;
  reject: (e: Error) => void;
}
let pending: Deferred[] = [];
let failNext: string | null = null;
vi.mock("../../src/api/files", () => ({
  uploadFile: (file: File) =>
    new Promise((resolve, reject) => {
      if (failNext) {
        const message = failNext;
        failNext = null;
        reject(new Error(message));
        return;
      }
      pending.push({ name: file.name, resolve: () => resolve(record(file.name, "text")), reject });
    }),
}));

beforeEach(() => {
  pending = [];
  failNext = null;
});

const txt = (n: string) => fileOf(n, 100, "text/plain");
const status = (r: { current: { items: { file: File; status: string }[] } }, name: string) =>
  r.current.items.find((i) => i.file.name === name)?.status;

test("a batch with one invalid file still uploads the rest; the invalid file is never sent", async () => {
  const onUploaded = vi.fn();
  const { result } = renderHook(() => useUploadQueue({}, onUploaded));
  act(() => result.current.add([txt("a.txt"), fileOf("bad.gif", 10), txt("b.txt")]));
  await waitFor(() => expect(pending.map((p) => p.name).sort()).toEqual(["a.txt", "b.txt"]));
  expect(status(result, "bad.gif")).toBe("failed");
  expect(result.current.items.find((i) => i.file.name === "bad.gif")?.error).toMatch(/not a supported type/);
  await act(async () => pending.forEach((p) => p.resolve()));
  await waitFor(() => expect(status(result, "a.txt")).toBe("ready"));
  expect(status(result, "b.txt")).toBe("ready");
  expect(onUploaded).toHaveBeenCalledTimes(2); // library refreshed on each success
});

test("at most two uploads run in parallel", async () => {
  const { result } = renderHook(() => useUploadQueue({}, vi.fn()));
  act(() => result.current.add(["1", "2", "3", "4"].map((n) => txt(`${n}.txt`))));
  await waitFor(() => expect(pending).toHaveLength(MAX_PARALLEL));
  expect(status(result, "3.txt")).toBe("queued");
  await act(async () => pending[0].resolve());
  await waitFor(() => expect(pending).toHaveLength(MAX_PARALLEL + 1));
});

test("transitions validating, uploading, processing, ready", async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true });
  try {
    const { result } = renderHook(() => useUploadQueue({}, vi.fn()));
    act(() => result.current.add([txt("a.txt")]));
    expect(status(result, "a.txt")).toBe("validating");
    await waitFor(() => expect(status(result, "a.txt")).toBe("uploading"));
    await act(async () => {
      await vi.advanceTimersByTimeAsync(PROCESSING_AFTER_MS + 50);
    });
    expect(status(result, "a.txt")).toBe("processing");
    await act(async () => pending[0].resolve());
    await waitFor(() => expect(status(result, "a.txt")).toBe("ready"));
  } finally {
    vi.useRealTimers();
  }
});

test("server error message is surfaced and retry works", async () => {
  const { result } = renderHook(() => useUploadQueue({}, vi.fn()));
  failNext = "Image files must be 5 MB or smaller.";
  act(() => result.current.add([txt("a.txt")]));
  await waitFor(() => expect(status(result, "a.txt")).toBe("failed"));
  expect(result.current.items[0].error).toBe("Image files must be 5 MB or smaller.");
  act(() => result.current.retry(result.current.items[0].id));
  await waitFor(() => expect(pending).toHaveLength(1));
  await act(async () => pending[0].resolve());
  await waitFor(() => expect(status(result, "a.txt")).toBe("ready"));
});

test("the per-type cap counts files already in the library", async () => {
  const { result } = renderHook(() => useUploadQueue({ text: 20 }, vi.fn()));
  act(() => result.current.add([txt("a.txt")]));
  await waitFor(() => expect(status(result, "a.txt")).toBe("failed"));
  expect(result.current.items[0].error).toMatch(/limit reached/i);
  expect(pending).toHaveLength(0);
});

test("clearFinished removes ready and failed items only", async () => {
  const { result } = renderHook(() => useUploadQueue({}, vi.fn()));
  act(() => result.current.add([txt("a.txt"), fileOf("bad.gif", 1)]));
  await waitFor(() => expect(status(result, "bad.gif")).toBe("failed"));
  act(() => result.current.clearFinished());
  expect(result.current.items.map((i) => i.file.name)).toEqual(["a.txt"]);
});
