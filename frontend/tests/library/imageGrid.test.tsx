import { fireEvent, render, screen } from "@testing-library/react";
import ImageGrid from "../../src/components/library/ImageGrid";
import { record } from "../helpers";

test("renders lazy thumbnails with filename alt text", () => {
  render(<ImageGrid files={[record("cat.png", "image"), record("dog.jpg", "image")]} />);
  const img = screen.getByAltText("cat.png");
  expect(img).toHaveAttribute("src", "https://bucket.example/cat.png");
  expect(img).toHaveAttribute("loading", "lazy");
  expect(screen.getAllByRole("listitem")).toHaveLength(2);
});

test("falls back when an image fails to load", () => {
  render(<ImageGrid files={[record("cat.png", "image")]} />);
  fireEvent.error(screen.getByAltText("cat.png"));
  expect(screen.getByText(/image unavailable/i)).toBeInTheDocument();
});
