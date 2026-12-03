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
  await expect(reply.getByLabel("Answer")).toContainText("cat.txt");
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
  await page.reload();
  const toggle = page.getByRole("button", { name: "Expand sidebar" });
  await expect(toggle).toBeVisible();
  await expect(page.getByRole("button", { name: /toggle library/i })).toHaveCount(0);
  await toggle.click();
  await expect(page.getByLabel("Library", { exact: true })).toHaveClass(/open/);
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth);
  expect(overflow).toBe(false);
});

test("answers show numbered citations and source chips, and New chat clears the conversation", async ({ page }) => {
  await ask(page, "Show me cats");
  const reply = page.locator(".bubble.assistant").last();
  await expect(reply.getByLabel("Sources")).toContainText("cat.txt", { timeout: 15_000 });
  await expect(reply.locator(".cite").first()).toHaveText("1");
  await expect(reply.getByRole("button", { name: "Copy to clipboard" })).toBeVisible();

  await page.getByRole("button", { name: /new chat/i }).click();
  await expect(page.getByRole("heading", { name: "What would you like to find?" })).toBeVisible();
  await expect(page.locator(".bubble")).toHaveCount(0);
  await expect(page.getByRole("button", { name: /new chat/i })).toBeDisabled();
});

test("the sidebar collapses on desktop", async ({ page }) => {
  await expect(page.getByLabel("Library", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Collapse sidebar" }).click();
  await expect(page.getByLabel("Library", { exact: true })).toBeHidden();
  await page.getByRole("button", { name: "Expand sidebar" }).click();
  await expect(page.getByLabel("Library", { exact: true })).toBeVisible();
});

test("messages sit on opposite sides and the theme switch works", async ({ page }) => {
  await ask(page, "Show me cats");
  const user = page.locator(".bubble.user").last();
  const reply = page.locator(".bubble.assistant").last();
  await expect(reply.getByLabel("Answer")).toBeVisible();
  const chat = await page.locator(".chat").boundingBox();
  const u = await user.boundingBox();
  const a = await reply.boundingBox();
  const box = await page.locator(".composer-row").boundingBox();
  // Both sides line up with the input box: replies on its left edge, the user's bubble on its right edge.
  expect(Math.abs(a!.x - box!.x)).toBeLessThan(2);
  expect(Math.abs(u!.x + u!.width - (box!.x + box!.width))).toBeLessThan(2);
  expect(chat!.width).toBeGreaterThan(box!.width);

  await expect(page.locator("html")).toHaveAttribute("data-theme", "light");
  await page.getByRole("button", { name: "Switch to dark mode" }).click();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
});

test("resizing to a phone width collapses the sidebar until it is expanded", async ({ page }) => {
  await expect(page.getByLabel("Library", { exact: true })).toBeVisible();
  await page.setViewportSize({ width: 390, height: 800 });
  await expect(page.getByLabel("Library", { exact: true })).not.toHaveClass(/open/);
  await expect(page.getByRole("button", { name: "Expand sidebar" })).toBeVisible();
  await page.getByRole("button", { name: "Expand sidebar" }).click();
  await expect(page.getByLabel("Library", { exact: true })).toHaveClass(/open/);
});

test("a long conversation scrolls inside the chat, never the whole page", async ({ page }) => {
  for (let i = 0; i < 5; i++) {
    await ask(page, "Show me cats");
    await expect(page.locator(".bubble.assistant").nth(i).getByLabel("Sources")).toBeVisible({ timeout: 15_000 });
  }
  const { pageOverflow, chatScrolls } = await page.evaluate(() => ({
    pageOverflow: document.documentElement.scrollHeight > window.innerHeight,
    chatScrolls: (document.querySelector(".messages") as HTMLElement).scrollHeight > (document.querySelector(".messages") as HTMLElement).clientHeight,
  }));
  expect(pageOverflow).toBe(false);
  expect(chatScrolls).toBe(true);
  await expect(page.locator(".composer-row")).toBeInViewport();
});
