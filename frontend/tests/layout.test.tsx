import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import AppShell from "../src/components/layout/AppShell";

test("shows the public-files / seven-day notice", () => {
  render(<AppShell sidebar={<div>side</div>}>main</AppShell>);
  expect(screen.getByRole("note")).toHaveTextContent(/publicly accessible/i);
  expect(screen.getByRole("note")).toHaveTextContent(/7 days/);
});

test("the library drawer toggles from the header button", async () => {
  render(<AppShell sidebar={<div>side</div>}>main</AppShell>);
  const toggle = screen.getByRole("button", { name: /toggle library/i });
  const drawer = screen.getByLabelText("Library");
  expect(drawer).not.toHaveClass("open");
  await userEvent.click(toggle);
  expect(drawer).toHaveClass("open");
  expect(toggle).toHaveAttribute("aria-expanded", "true");
  await userEvent.click(toggle);
  expect(drawer).not.toHaveClass("open");
});
