import { countPdfPages } from "../../src/validation/pdfPages";
import { fileOf } from "../helpers";

const pdf = fileOf("a.pdf", 100, "application/pdf");

test("reports the page count and destroys the document", async () => {
  const destroy = vi.fn();
  expect(await countPdfPages(pdf, async () => ({ numPages: 50, destroy }))).toEqual({ ok: true, pages: 50 });
  expect(destroy).toHaveBeenCalled();
});

test("encrypted and corrupt PDFs give distinct reasons", async () => {
  const encrypted = Object.assign(new Error("pw"), { name: "PasswordException" });
  expect(await countPdfPages(pdf, async () => Promise.reject(encrypted))).toEqual({ ok: false, reason: "encrypted" });
  expect(await countPdfPages(pdf, async () => Promise.reject(new Error("bad")))).toEqual({ ok: false, reason: "unreadable" });
});
