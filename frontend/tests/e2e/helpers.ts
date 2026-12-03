import { expect, type Page } from "@playwright/test";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));

export const fixture = (name: string) => path.resolve(here, ".fixtures", name);

export async function resetBackend() {
  const res = await fetch("http://localhost:8010/e2e-reset", { method: "POST" });
  expect(res.ok).toBeTruthy();
}

export async function uploadFiles(page: Page, ...names: string[]) {
  await page.getByTestId("file-input").setInputFiles(names.map(fixture));
}

export const sidebar = (page: Page) => page.locator(".library");
