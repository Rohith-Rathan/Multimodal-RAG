import { render, screen } from "@testing-library/react";
import EmptyResults from "../../src/components/results/EmptyResults";
import TextResult from "../../src/components/results/TextResult";
import { hit } from "../helpers";

test("text result shows the excerpt, source filename and score", () => {
  render(<TextResult result={hit("cats.txt", "text", { excerpt: "Cats nap in the sun.", score: 0.874 })} />);
  expect(screen.getByRole("link", { name: "cats.txt" })).toHaveAttribute("href", "https://bucket.example/cats.txt");
  expect(screen.getByText("Cats nap in the sun.")).toBeInTheDocument();
  expect(screen.getByText("87% match")).toBeInTheDocument();
});

test("empty results message defaults and honours the server notice", () => {
  const { rerender } = render(<EmptyResults />);
  expect(screen.getByText("No relevant content found.")).toBeInTheDocument();
  rerender(<EmptyResults notice="Nothing matched." />);
  expect(screen.getByText("Nothing matched.")).toBeInTheDocument();
});
