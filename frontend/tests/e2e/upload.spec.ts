import { expect, test } from "@playwright/test";
import { fixture, resetBackend, sidebar, uploadFiles } from "./helpers";

test.beforeEach(async ({ page }) => {
  await resetBackend();
  await page.goto("/");
  await expect(page.getByText(/library is empty/i)).toBeVisible();
});

test("acceptance 1, 8: one file of each type uploads, and the library survives a refresh", async ({ page }) => {
  await uploadFiles(page, "cat.txt", "ok.pdf", "cat.png", "tone.wav", "clip.mp4");
  for (const name of ["cat.txt", "ok.pdf", "tone.wav", "clip.mp4"]) {
    await expect(sidebar(page).getByText(name)).toBeVisible({ timeout: 30_000 });
  }
  await expect(sidebar(page).getByAltText("cat.png")).toBeVisible();
  for (const group of ["Text", "PDF", "Images", "Audio", "Video"]) {
    await expect(sidebar(page).getByRole("region", { name: group }).getByText("1/20")).toBeVisible();
  }
  await page.reload();
  await expect(sidebar(page).getByText("cat.txt")).toBeVisible();
  await expect(sidebar(page).getByAltText("cat.png")).toBeVisible();
  await expect(sidebar(page).getByText("clip.mp4")).toBeVisible();
});

test("acceptance 7: over-limit and unsupported files are rejected in the browser and never uploaded", async ({ page }) => {
  const requests: string[] = [];
  page.on("request", (r) => {
    if (r.method() === "POST" && r.url().endsWith("/api/files")) requests.push(r.url());
  });
  await uploadFiles(page, "big.png", "notes.gif", "long.wav", "long.mp4", "pages51.pdf");
  const queue = page.locator(".upload-queue");
  await expect(queue.getByText(/Image files must be 5 MB or smaller/)).toBeVisible();
  await expect(queue.getByText(/not a supported type/)).toBeVisible();
  await expect(queue.getByText(/Audio files can be at most 60 seconds/)).toBeVisible();
  await expect(queue.getByText(/Video files can be at most 30 seconds/)).toBeVisible();
  await expect(queue.getByText(/PDF files can have at most 50 pages \(this file has 51\)/)).toBeVisible({ timeout: 30_000 });
  expect(requests).toEqual([]);
  await expect(page.getByText(/library is empty/i)).toBeVisible();
});

test("boundary: a 50-page PDF is accepted", async ({ page }) => {
  await uploadFiles(page, "pages50.pdf");
  await expect(sidebar(page).getByText("pages50.pdf")).toBeVisible({ timeout: 30_000 });
});

test("a batch with one invalid file still uploads the others", async ({ page }) => {
  await uploadFiles(page, "notes.gif", "cat.txt");
  await expect(sidebar(page).getByText("cat.txt")).toBeVisible({ timeout: 30_000 });
  await expect(page.locator(".upload-queue").getByText(/not a supported type/)).toBeVisible();
});

test("the server enforces the same limit when the browser check is bypassed", async ({ request }) => {
  const fs = await import("node:fs");
  const res = await request.post("http://localhost:8010/api/files", {
    multipart: { file: { name: "long.wav", mimeType: "audio/wav", buffer: fs.readFileSync(fixture("long.wav")) } },
  });
  expect(res.status()).toBe(422);
  expect((await res.json()).error.code).toBe("DURATION_EXCEEDED");
});
