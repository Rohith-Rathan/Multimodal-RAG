import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import AppShell from "../src/components/layout/AppShell";

test("shows the public-files / seven-day notice", () => {
  render(<AppShell sidebar={<div>side</div>}>main</AppShell>);
  expect(screen.getByRole("note")).toHaveTextContent(/publicly accessible/i);
  expect(screen.getByRole("note")).toHaveTextContent(/7 days/);
});

test("the sidebar is open by default and one button collapses and expands it", async () => {
  render(<AppShell sidebar={<div>side</div>}>main</AppShell>);
  const drawer = screen.getByLabelText("Library");
  expect(drawer).toHaveClass("open");
  expect(screen.queryByRole("button", { name: /toggle library/i })).toBeNull(); // no hamburger
  await userEvent.click(screen.getByRole("button", { name: "Collapse sidebar" }));
  expect(drawer).not.toHaveClass("open");
  await userEvent.click(screen.getByRole("button", { name: "Expand sidebar" }));
  expect(drawer).toHaveClass("open");
});

test("the sidebar starts closed on a phone-sized screen", () => {
  const original = window.matchMedia;
  window.matchMedia = ((q: string) => ({ matches: q.includes("max-width: 767px"), media: q, addEventListener() {}, removeEventListener() {} })) as unknown as typeof window.matchMedia;
  try {
    render(<AppShell sidebar={<div>side</div>}>main</AppShell>);
    expect(screen.getByLabelText("Library")).not.toHaveClass("open");
    expect(screen.getByRole("button", { name: "Expand sidebar" })).toBeInTheDocument();
  } finally {
    window.matchMedia = original;
  }
});

test("New chat is disabled until there is a conversation, then calls back", async () => {
  const onNewChat = vi.fn();
  const { rerender } = render(<AppShell sidebar={<div />} onNewChat={onNewChat}>main</AppShell>);
  expect(screen.getByRole("button", { name: /new chat/i })).toBeDisabled();
  rerender(<AppShell sidebar={<div />} onNewChat={onNewChat} canStartNew>main</AppShell>);
  await userEvent.click(screen.getByRole("button", { name: /new chat/i }));
  expect(onNewChat).toHaveBeenCalledOnce();
});
