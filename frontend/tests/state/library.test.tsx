import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { LibraryProvider, useLibrary } from "../../src/state/LibraryContext";
import { record } from "../helpers";

// A plain function (not vi.fn): vitest's call tracking would re-report the rejected promise.
let impl: () => Promise<unknown> = async () => ({ groups: {}, limits: {} });
vi.mock("../../src/api/files", () => ({ listFiles: () => impl() }));

function Probe() {
  const lib = useLibrary();
  return (
    <div>
      <span data-testid="loading">{String(lib.loading)}</span>
      <span data-testid="error">{lib.error ?? ""}</span>
      <span data-testid="names">{(lib.groups.text ?? []).map((f) => f.filename).join(",")}</span>
      <button onClick={() => void lib.refresh()}>refresh</button>
    </div>
  );
}

test("loads on mount", async () => {
  impl = async () => ({ groups: { text: [record("a.txt", "text")] }, limits: {} });
  render(<LibraryProvider><Probe /></LibraryProvider>);
  expect(screen.getByTestId("loading")).toHaveTextContent("true");
  expect(await screen.findByText("a.txt")).toBeInTheDocument();
  expect(screen.getByTestId("loading")).toHaveTextContent("false");
});

test("refresh picks up new files", async () => {
  let calls = 0;
  impl = async () => (++calls === 1 ? { groups: {}, limits: {} } : { groups: { text: [record("new.txt", "text")] }, limits: {} });
  render(<LibraryProvider><Probe /></LibraryProvider>);
  await screen.findByText("false", { selector: "[data-testid=loading]" });
  await userEvent.click(screen.getByRole("button", { name: "refresh" }));
  expect(await screen.findByText("new.txt")).toBeInTheDocument();
});

test("exposes an error state", async () => {
  impl = () => Promise.reject(new Error("Database is down"));
  render(<LibraryProvider><Probe /></LibraryProvider>);
  expect(await screen.findByText("Database is down")).toBeInTheDocument();
  expect(screen.getByTestId("loading")).toHaveTextContent("false");
});
