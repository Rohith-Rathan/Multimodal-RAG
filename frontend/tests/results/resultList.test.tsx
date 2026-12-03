import { render, screen } from "@testing-library/react";
import ResultList from "../../src/components/results/ResultList";
import { emptyChat, hit } from "../helpers";

test("answer with sources first, then text and grouped media", () => {
  const { container } = render(
    <ResultList
      response={emptyChat({
        answer: "Cats nap [cats.txt].",
        answer_sources: [{ file_id: "t", filename: "cats.txt" }],
        text_results: [hit("cats.txt", "text", { excerpt: "Cats nap." })],
        media_results: [hit("c.png", "image"), hit("m.mp3", "audio"), hit("v.mp4", "video")],
      })}
    />,
  );
  expect(screen.getByLabelText("Sources")).toHaveTextContent("Sources1cats.txt");
  expect(screen.getByLabelText("Source 1: cats.txt")).toHaveTextContent("1");
  expect(screen.getByLabelText("Text results")).toBeInTheDocument();
  expect(screen.getByLabelText("Image results")).toBeInTheDocument();
  expect(container.querySelector("audio")).not.toBeNull();
  expect(container.querySelector("video")).not.toBeNull();
  const order = Array.from(container.querySelectorAll("section")).map((s) => s.getAttribute("aria-label"));
  expect(order).toEqual(["Answer", "Text results", "Image results", "Audio results", "Video results"]);
});

test("media only: no answer block", () => {
  render(<ResultList response={emptyChat({ media_results: [hit("c.png", "image")], notice: "No relevant text was found to answer from." })} />);
  expect(screen.queryByLabelText("Answer")).toBeNull();
  expect(screen.getByAltText("c.png")).toBeInTheDocument();
  expect(screen.getByText(/no relevant text/i)).toBeInTheDocument();
});

test("empty response shows the empty message", () => {
  render(<ResultList response={emptyChat({ notice: "No relevant content found." })} />);
  expect(screen.getByText("No relevant content found.")).toBeInTheDocument();
});

test("answer error is a non-blocking note and results still show", () => {
  render(
    <ResultList
      response={emptyChat({
        answer_error: "ANSWER_FAILED",
        text_results: [hit("cats.txt", "text", { excerpt: "Cats nap." })],
      })}
    />,
  );
  expect(screen.getByText(/answer could not be generated/i)).toBeInTheDocument();
  expect(screen.getByText("Cats nap.")).toBeInTheDocument();
});

test("each unverified citation gets a warning", () => {
  render(
    <ResultList
      response={emptyChat({ answer: "x [fake.pdf]", unverified_citations: ["fake.pdf", "ghost.txt"] })}
    />,
  );
  expect(screen.getAllByRole("alert")).toHaveLength(2);
  expect(screen.getByText(/fake.pdf/, { selector: ".warning" })).toBeInTheDocument();
});
