import { LIMITS } from "../../src/limits";
import { validateFile } from "../../src/validation/fileRules";
import { fileOf } from "../helpers";

const duration = vi.fn();
const pages = vi.fn();
vi.mock("../../src/validation/mediaDuration", () => ({ readMediaDuration: (...a: unknown[]) => duration(...a) }));
vi.mock("../../src/validation/pdfPages", () => ({ countPdfPages: (...a: unknown[]) => pages(...a) }));

beforeEach(() => {
  duration.mockReset().mockResolvedValue({ ok: true, seconds: 5 });
  pages.mockReset().mockResolvedValue({ ok: true, pages: 3 });
});

const msg = async (f: File, ctx = {}) => {
  const r = await validateFile(f, ctx);
  return r.ok ? null : r.message;
};

test.each([
  ["a.txt", "text"],
  ["a.pdf", "pdf"],
  ["a.PNG", "image"],
  ["a.jpg", "image"],
  ["a.webp", "image"],
  ["a.mp3", "audio"],
  ["a.wav", "audio"],
  ["a.mp4", "video"],
] as const)("accepts %s as %s", async (name, modality) => {
  expect(await validateFile(fileOf(name, 100))).toEqual({ ok: true, modality });
});

test.each(["text", "pdf", "image", "audio", "video"] as const)("size boundary for %s", async (modality) => {
  const ext = LIMITS[modality].extensions[0];
  const max = LIMITS[modality].maxSizeBytes;
  expect(await msg(fileOf(`f${ext}`, max))).toBeNull();
  const over = await msg(fileOf(`f${ext}`, max + 1));
  expect(over).toMatch(new RegExp(`${LIMITS[modality].label} files must be .* or smaller`));
});

test("unsupported type names the allowed types", async () => {
  expect(await msg(fileOf("x.gif", 10))).toMatch(/not a supported type.*\.txt/);
  expect(await msg(fileOf("noext", 10))).toMatch(/not a supported type/);
});

test("empty file rejected", async () => {
  expect(await msg(fileOf("a.txt", 0))).toMatch(/empty/);
});

test("per-type count cap", async () => {
  expect(await msg(fileOf("a.png", 10), { counts: { image: 20 } })).toMatch(/Image limit reached: 20 of 20/);
  expect(await msg(fileOf("a.png", 10), { counts: { image: 19 } })).toBeNull();
  expect(await msg(fileOf("a.png", 10), { counts: { image: 20 }, ignoreCount: true })).toBeNull();
});

test("audio and video duration boundaries", async () => {
  duration.mockResolvedValue({ ok: true, seconds: 60 });
  expect(await msg(fileOf("a.mp3", 10))).toBeNull();
  duration.mockResolvedValue({ ok: true, seconds: 61 });
  expect(await msg(fileOf("a.mp3", 10))).toMatch(/at most 60 seconds.*61 s/);
  duration.mockResolvedValue({ ok: true, seconds: 30 });
  expect(await msg(fileOf("a.mp4", 10))).toBeNull();
  duration.mockResolvedValue({ ok: true, seconds: 31 });
  expect(await msg(fileOf("a.mp4", 10))).toMatch(/at most 30 seconds/);
  duration.mockResolvedValue({ ok: false });
  expect(await msg(fileOf("a.mp4", 10))).toMatch(/could not be read/);
});

test("PDF page boundary, encrypted and unreadable", async () => {
  pages.mockResolvedValue({ ok: true, pages: 50 });
  expect(await msg(fileOf("a.pdf", 10))).toBeNull();
  pages.mockResolvedValue({ ok: true, pages: 51 });
  expect(await msg(fileOf("a.pdf", 10))).toMatch(/at most 50 pages.*has 51/);
  pages.mockResolvedValue({ ok: false, reason: "encrypted" });
  expect(await msg(fileOf("a.pdf", 10))).toMatch(/password-protected/);
  pages.mockResolvedValue({ ok: false, reason: "unreadable" });
  expect(await msg(fileOf("a.pdf", 10))).toMatch(/could not be read/);
});

test("expensive checks are skipped for files already over the size limit", async () => {
  await validateFile(fileOf("a.pdf", LIMITS.pdf.maxSizeBytes + 1));
  expect(pages).not.toHaveBeenCalled();
});
