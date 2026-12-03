import { fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import UploadItem from "../../src/components/upload/UploadItem";
import UploadZone from "../../src/components/upload/UploadZone";
import { fileOf } from "../helpers";

test("the picker adds the chosen files", async () => {
  const onFiles = vi.fn();
  render(<UploadZone onFiles={onFiles} />);
  const input = screen.getByTestId("file-input");
  expect(input).toHaveAttribute("multiple");
  await userEvent.upload(input, [fileOf("a.txt", 5), fileOf("b.png", 5)]);
  expect(onFiles).toHaveBeenCalledTimes(1);
  expect(onFiles.mock.calls[0][0].map((f: File) => f.name)).toEqual(["a.txt", "b.png"]);
});

test("dropping files adds them", () => {
  const onFiles = vi.fn();
  render(<UploadZone onFiles={onFiles} />);
  fireEvent.drop(screen.getByTestId("upload-zone"), { dataTransfer: { files: [fileOf("a.txt", 5)] } });
  expect(onFiles.mock.calls[0][0][0].name).toBe("a.txt");
});

test("the choose button is keyboard accessible", async () => {
  render(<UploadZone onFiles={vi.fn()} />);
  await userEvent.tab();
  expect(screen.getByRole("button", { name: /choose files/i })).toHaveFocus();
});

test("an item shows its rejection message with retry, and ready state", async () => {
  const onRetry = vi.fn();
  const base = { id: 1, file: fileOf("a.gif", 1) };
  const { rerender } = render(
    <ul><UploadItem item={{ ...base, status: "failed", error: "Not a supported type." }} onRetry={onRetry} /></ul>,
  );
  expect(screen.getByRole("alert")).toHaveTextContent("Not a supported type.");
  await userEvent.click(screen.getByRole("button", { name: /retry/i }));
  expect(onRetry).toHaveBeenCalledWith(1);
  rerender(<ul><UploadItem item={{ ...base, status: "ready" }} onRetry={onRetry} /></ul>);
  expect(screen.getByText("Ready")).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: /retry/i })).toBeNull();
});
