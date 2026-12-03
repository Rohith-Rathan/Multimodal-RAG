import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import ChatPanel from "../../src/components/chat/ChatPanel";
import { emptyChat, fileOf, hit } from "../helpers";

const sendChat = vi.fn();
const sendChatFile = vi.fn();
const listFiles = vi.fn();
const uploadFile = vi.fn();
vi.mock("../../src/api/chat", () => ({
  sendChat: (...a: unknown[]) => sendChat(...a),
  sendChatFile: (...a: unknown[]) => sendChatFile(...a),
}));
vi.mock("../../src/api/files", () => ({
  listFiles: (...a: unknown[]) => listFiles(...a),
  uploadFile: (...a: unknown[]) => uploadFile(...a),
}));

beforeEach(() => {
  vi.clearAllMocks();
  vi.stubGlobal("URL", { createObjectURL: () => "blob:preview", revokeObjectURL: () => {} });
});
afterEach(() => vi.unstubAllGlobals());

test("an over-limit file is rejected with a message and not attached", async () => {
  render(<ChatPanel />);
  await userEvent.upload(screen.getByTestId("attach-input"), fileOf("big.png", 6 * 1024 * 1024, "image/png"));
  expect(await screen.findByRole("alert")).toHaveTextContent(/Image files must be 5 MB or smaller/);
  expect(screen.queryByRole("button", { name: /remove big.png/i })).toBeNull();
});

test("attach, remove, then send the multipart request; the library is untouched", async () => {
  sendChatFile.mockResolvedValue(emptyChat({ media_results: [hit("cat.png", "image")] }));
  render(<ChatPanel />);
  const input = screen.getByTestId("attach-input");
  const file = fileOf("query.png", 1000, "image/png");

  await userEvent.upload(input, file);
  await userEvent.click(await screen.findByRole("button", { name: /remove query.png/i }));
  expect(screen.queryByText("query.png")).toBeNull();

  await userEvent.upload(input, file);
  await screen.findByRole("button", { name: /remove query.png/i });
  await userEvent.click(screen.getByRole("button", { name: "Send" }));

  await waitFor(() => expect(sendChatFile).toHaveBeenCalledTimes(1));
  expect(sendChatFile.mock.calls[0][0]).toBe(file);
  expect(sendChatFile.mock.calls[0][1]).toBeNull(); // file only, no message
  expect(sendChat).not.toHaveBeenCalled();
  expect(uploadFile).not.toHaveBeenCalled(); // never added to the library
  expect(listFiles).not.toHaveBeenCalled();
  expect(await screen.findByAltText("cat.png")).toBeInTheDocument(); // result gallery
  expect(screen.getAllByAltText("query.png")[0]).toHaveAttribute("src", "blob:preview"); // attachment preview
});

test("file plus message sends both", async () => {
  sendChatFile.mockResolvedValue(emptyChat());
  render(<ChatPanel />);
  await userEvent.upload(screen.getByTestId("attach-input"), fileOf("q.png", 100, "image/png"));
  await screen.findByRole("button", { name: /remove q.png/i });
  await userEvent.type(screen.getByLabelText("Message"), "what is this{Enter}");
  await waitFor(() => expect(sendChatFile).toHaveBeenCalledWith(expect.any(File), "what is this", expect.anything()));
});
