import { render, screen } from "@testing-library/react";
import AnswerText from "../../src/components/results/AnswerText";

const sources = [
  { filename: "a.txt", url: "https://x/a.txt" },
  { filename: "b.pdf", url: "https://x/b.pdf" },
];

test("citations become numbered links to their source", () => {
  render(<AnswerText text="Cats nap [a.txt] and play [b.pdf]." sources={sources} />);
  expect(screen.getByRole("link", { name: "Source 1: a.txt" })).toHaveAttribute("href", "https://x/a.txt");
  expect(screen.getByRole("link", { name: "Source 2: b.pdf" })).toHaveTextContent("2");
});

test("an unknown citation stays as plain text", () => {
  render(<AnswerText text="Claim [ghost.txt]." sources={sources} />);
  expect(screen.queryByRole("link")).toBeNull();
  expect(screen.getByText(/\[ghost\.txt\]/)).toBeInTheDocument();
});

test("dash lines render as a list and paragraphs stay separate", () => {
  const { container } = render(<AnswerText text={"Intro line\n- one [a.txt]\n- two"} sources={sources} />);
  expect(container.querySelectorAll("li")).toHaveLength(2);
  expect(container.querySelectorAll("p")).toHaveLength(1);
});

test("markup in the answer is never interpreted as HTML", () => {
  const { container } = render(<AnswerText text={"<img src=x onerror=alert(1)> hi"} sources={sources} />);
  expect(container.querySelector("img")).toBeNull();
});
