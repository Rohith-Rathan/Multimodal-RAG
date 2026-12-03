import { readMediaDuration } from "../../src/validation/mediaDuration";
import { fileOf } from "../helpers";

interface FakeEl {
  preload: string;
  src: string;
  duration: number;
  onloadedmetadata?: () => void;
  onerror?: () => void;
  removeAttribute: () => void;
}

function stub(fire: (el: FakeEl) => void) {
  const revoke = vi.fn();
  vi.stubGlobal("URL", { createObjectURL: () => "blob:x", revokeObjectURL: revoke });
  const el: FakeEl = { preload: "", src: "", duration: 0, removeAttribute: () => {} };
  Object.defineProperty(el, "src", {
    set() {
      queueMicrotask(() => fire(el));
    },
  });
  vi.spyOn(document, "createElement").mockReturnValue(el as unknown as HTMLElement);
  return revoke;
}

afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

test("returns the duration and revokes the object URL", async () => {
  const revoke = stub((el) => {
    el.duration = 60;
    el.onloadedmetadata?.();
  });
  expect(await readMediaDuration(fileOf("a.mp3", 10), "audio")).toEqual({ ok: true, seconds: 60 });
  expect(revoke).toHaveBeenCalledWith("blob:x");
});

test("a metadata error is reported as unreadable", async () => {
  const revoke = stub((el) => el.onerror?.());
  expect(await readMediaDuration(fileOf("a.mp4", 10), "video")).toEqual({ ok: false });
  expect(revoke).toHaveBeenCalled();
});

test("non-finite duration is unreadable", async () => {
  stub((el) => {
    el.duration = Infinity;
    el.onloadedmetadata?.();
  });
  expect(await readMediaDuration(fileOf("a.mp4", 10), "video")).toEqual({ ok: false });
});
