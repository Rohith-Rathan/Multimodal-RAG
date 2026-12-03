import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import Library from "../../src/components/library/Library";
import { LibraryProvider } from "../../src/state/LibraryContext";
import { record } from "../helpers";

const listFiles = vi.fn();
vi.mock("../../src/api/files", () => ({ listFiles: (...a: unknown[]) => listFiles(...a) }));

const show = () => render(<LibraryProvider><Library /></LibraryProvider>);
beforeEach(() => listFiles.mockReset());

test("groups by modality with counts out of 20; a many-chunk file appears once", async () => {
  const big = { ...record("big.pdf", "pdf"), chunk_count: 80 };
  listFiles.mockResolvedValue({
    groups: { text: [record("a.txt", "text")], pdf: [big], image: [record("c.png", "image")], audio: [], video: [] },
    limits: {},
  });
  show();
  expect(await screen.findByRole("region", { name: "PDF" })).toBeInTheDocument();
  const pdf = screen.getByRole("region", { name: "PDF" });
  expect(within(pdf).getAllByText("big.pdf")).toHaveLength(1);
  expect(within(pdf).getByText("1/20")).toBeInTheDocument();
  expect(within(screen.getByRole("region", { name: "Audio" })).getByText(/nothing uploaded/i)).toBeInTheDocument();
  expect(screen.getAllByRole("region")).toHaveLength(5);
});

test("shows a skeleton while loading and a hint when empty", async () => {
  listFiles.mockResolvedValue({ groups: {}, limits: {} });
  show();
  expect(screen.getByLabelText(/loading library/i)).toBeInTheDocument();
  expect(await screen.findByText(/library is empty/i)).toBeInTheDocument();
});

test("error with retry", async () => {
  listFiles.mockRejectedValueOnce(new Error("Cannot reach the server."));
  listFiles.mockResolvedValueOnce({ groups: { text: [record("a.txt", "text")] }, limits: {} });
  show();
  expect(await screen.findByRole("alert")).toHaveTextContent("Cannot reach the server.");
  await userEvent.click(screen.getByRole("button", { name: /retry/i }));
  expect(await screen.findByText("a.txt")).toBeInTheDocument();
});
