import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import ChatPanel from "../../src/components/chat/ChatPanel";
import Composer from "../../src/components/chat/Composer";
import { emptyChat } from "../helpers";

const sendChat = vi.fn();
vi.mock("../../src/api/chat", () => ({ sendChat: (...a: unknown[]) => sendChat(...a), sendChatFile: vi.fn() }));

test("send is disabled while empty or pending", async () => {
  const { rerender } = render(<Composer pending={false} onSend={vi.fn()} />);
  expect(screen.getByRole("button", { name: "Send" })).toBeDisabled();
  await userEvent.type(screen.getByLabelText("Message"), "hi");
  expect(screen.getByRole("button", { name: "Send" })).toBeEnabled();
  rerender(<Composer pending onSend={vi.fn()} />);
  expect(screen.getByRole("button", { name: "Send" })).toBeDisabled();
});

test("Enter sends, Shift+Enter does not", async () => {
  const onSend = vi.fn();
  render(<Composer pending={false} onSend={onSend} />);
  const box = screen.getByLabelText("Message");
  await userEvent.type(box, "line1{Shift>}{Enter}{/Shift}line2");
  expect(onSend).not.toHaveBeenCalled();
  await userEvent.type(box, "{Enter}");
  expect(onSend).toHaveBeenCalledWith("line1\nline2", undefined);
  expect(box).toHaveValue("");
});

test("sending text posts to the chat API and renders a Searching bubble, then the answer", async () => {
  let release: (v: unknown) => void = () => {};
  sendChat.mockImplementation(() => new Promise((r) => (release = r)));
  render(<ChatPanel />);
  await userEvent.type(screen.getByLabelText("Message"), "Show me cats{Enter}");
  expect(sendChat).toHaveBeenCalledWith("Show me cats", expect.anything());
  expect(screen.getByText("Show me cats")).toBeInTheDocument();
  expect(screen.getByText(/searching/i)).toBeInTheDocument();
  release(emptyChat({ answer: "Cats are great [cats.txt]." }));
  expect(await screen.findByText(/cats are great/i)).toBeInTheDocument();
});

test("an API failure shows its message with retry", async () => {
  sendChat.mockRejectedValueOnce(new Error("The answer service is unavailable."));
  sendChat.mockResolvedValueOnce(emptyChat({ answer: "back" }));
  render(<ChatPanel />);
  await userEvent.type(screen.getByLabelText("Message"), "hello{Enter}");
  expect(await screen.findByRole("alert")).toHaveTextContent("The answer service is unavailable.");
  await userEvent.click(screen.getByRole("button", { name: /retry/i }));
  expect(await screen.findByText("back")).toBeInTheDocument();
});
