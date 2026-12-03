import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import AppShell from "../src/components/layout/AppShell";

beforeEach(() => {
  window.localStorage.clear();
  delete document.documentElement.dataset.theme;
});

test("light theme is the default, whatever the OS prefers", () => {
  render(<AppShell sidebar={<div />}>main</AppShell>);
  expect(document.documentElement.dataset.theme).toBe("light");
  expect(screen.getByRole("button", { name: "Switch to dark mode" })).toBeInTheDocument();
});

test("the switch toggles the theme and remembers it", async () => {
  const { unmount } = render(<AppShell sidebar={<div />}>main</AppShell>);
  await userEvent.click(screen.getByRole("button", { name: "Switch to dark mode" }));
  expect(document.documentElement.dataset.theme).toBe("dark");
  expect(window.localStorage.getItem("theme")).toBe("dark");
  unmount();
  render(<AppShell sidebar={<div />}>main</AppShell>);
  expect(document.documentElement.dataset.theme).toBe("dark");
  await userEvent.click(screen.getByRole("button", { name: "Switch to light mode" }));
  expect(document.documentElement.dataset.theme).toBe("light");
});
