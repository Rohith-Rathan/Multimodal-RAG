import { act, render, renderHook, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import ResultList from "../../src/components/results/ResultList";
import { useTypewriter } from "../../src/state/useTypewriter";
import { emptyChat } from "../helpers";

test("the copy button writes the answer text to the clipboard", async () => {
  const user = userEvent.setup();
  render(<ResultList response={emptyChat({ answer: "Cats nap.", answer_sources: [] })} />);
  await user.click(screen.getByRole("button", { name: "Copy to clipboard" }));
  expect(await navigator.clipboard.readText()).toBe("Cats nap.");
  expect(await screen.findByRole("button", { name: "Copied" })).toBeInTheDocument();
});

test("no copy button when there is no answer", () => {
  render(<ResultList response={emptyChat({ notice: "No relevant text was found to answer from.", media_results: [] })} />);
  expect(screen.queryByRole("button", { name: /copy/i })).toBeNull();
});

describe("typing effect", () => {
  beforeEach(() => vi.useFakeTimers());
  afterEach(() => vi.useRealTimers());

  test("reveals the text progressively and keeps a citation whole", () => {
    const text = "Cats nap [my notes.txt] daily.";
    const { result } = renderHook(() => useTypewriter(text, true));
    expect(result.current.done).toBe(false);
    const seen: string[] = [];
    for (let i = 0; i < 40 && !result.current.done; i++) {
      act(() => void vi.advanceTimersByTime(16));
      seen.push(result.current.visible);
    }
    expect(result.current.visible).toBe(text);
    expect(result.current.done).toBe(true);
    // a partial citation never shows
    expect(seen.some((v) => /\[my(?! notes\.txt\])/.test(v) && !v.includes("notes.txt]"))).toBe(false);
  });

  test("disabled means instant", () => {
    const { result } = renderHook(() => useTypewriter("Hello there", false));
    expect(result.current).toEqual({ visible: "Hello there", done: true });
  });
});
