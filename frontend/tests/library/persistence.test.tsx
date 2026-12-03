import { render, screen } from "@testing-library/react";
import Library from "../../src/components/library/Library";
import { LibraryProvider } from "../../src/state/LibraryContext";
import { record } from "../helpers";

const listFiles = vi.fn();
vi.mock("../../src/api/files", () => ({ listFiles: (...a: unknown[]) => listFiles(...a) }));

test("the same list is rendered again after a remount (reload)", async () => {
  listFiles.mockResolvedValue({ groups: { text: [record("keep.txt", "text")] }, limits: {} });
  const first = render(<LibraryProvider><Library /></LibraryProvider>);
  expect(await screen.findByText("keep.txt")).toBeInTheDocument();
  first.unmount();
  render(<LibraryProvider><Library /></LibraryProvider>);
  expect(await screen.findByText("keep.txt")).toBeInTheDocument();
  expect(listFiles).toHaveBeenCalledTimes(2); // always loaded from the API
});
