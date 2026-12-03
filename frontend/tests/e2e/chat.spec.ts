import { expect, test } from "@playwright/test";
import { fixture, resetBackend, uploadFiles } from "./helpers";

test.beforeEach(async ({ page }) => {
  await resetBackend();
  await page.goto("/");
  await uploadFiles(page, "cat.txt", "other.txt", "cat.png", "other.png");
  await expect(page.locator(".library").getByAltText("cat.png")).toBeVisible({ timeout: 30_000 });
  await expect(page.locator(".library").getByText("other.txt")).toBeVisible({ timeout: 30_000 });
});

async function ask(page: import("@playwright/test").Page, text: string) {
  await page.getByLabel("Message").fill(text);
  await page.getByRole("button", { name: "Send" }).click();
}

test("acceptance 4: 'Show me cats' returns the cat text, an answer and the cat image", async ({ page }) => {
  await ask(page, "Show me cats");
  const reply = page.locator(".bubble.assistant").last();
  await expect(reply.getByLabel("Answer")).toContainText("Cats are described");
  await expect(reply.getByLabel("Answer")).toContainText("Sources: cat.txt");
  await expect(reply.getByLabel("Text results").getByText("cat.txt")).toBeVisible();
  await expect(reply.getByLabel("Image results").getByAltText("cat.png")).toBeVisible();
  await expect(reply.getByAltText("other.png")).toHaveCount(0);
  await expect(reply.getByText("other.txt")).toHaveCount(0);
});

test("acceptance 5: an unrelated query returns no irrelevant content", async ({ page }) => {
  await ask(page, "quarterly tax law in Peru");
  const reply = page.locator(".bubble.assistant").last();
  await expect(reply.getByText(/no relevant content found/i)).toBeVisible();
  await expect(reply.locator("img, audio, video, .text-result")).toHaveCount(0);
});

test("acceptance 6: attaching an image returns similar images and adds nothing to the library", async ({ page }) => {
  await page.getByTestId("attach-input").setInputFiles(fixture("cat-query.png"));
  await expect(page.getByRole("button", { name: /remove cat-query.png/i })).toBeVisible();
  await page.getByRole("button", { name: "Send" }).click();
  const reply = page.locator(".bubble.assistant").last();
  await expect(reply.getByLabel("Image results").getByAltText("cat.png")).toBeVisible();
  await expect(reply.getByAltText("other.png")).toHaveCount(0);
  await expect(page.locator(".bubble.user").getByAltText("cat-query.png")).toBeVisible(); // attachment preview
  const library = page.locator(".library");
  await expect(library.getByRole("region", { name: "Images" }).getByText("2/20")).toBeVisible();
  await expect(library.getByAltText("cat-query.png")).toHaveCount(0);
});

test("an over-limit attachment is rejected with a message", async ({ page }) => {
  await page.getByTestId("attach-input").setInputFiles(fixture("big.png"));
  await expect(page.getByRole("alert")).toContainText(/Image files must be 5 MB or smaller/);
});

test("the mobile layout shows the library in a drawer", async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 740 });
  const toggle = page.getByRole("button", { name: /toggle library/i });
  await expect(toggle).toBeVisible();
  await toggle.click();
  await expect(page.getByLabel("Library", { exact: true })).toHaveClass(/open/);
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth);
  expect(overflow).toBe(false);
});
