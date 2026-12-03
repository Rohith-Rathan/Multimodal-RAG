import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import AudioResult from "../../src/components/results/AudioResult";
import ImageGallery from "../../src/components/results/ImageGallery";
import VideoResult from "../../src/components/results/VideoResult";
import { hit } from "../helpers";

test("audio and video use native controls and the preview URL", () => {
  const { container } = render(
    <>
      <AudioResult result={hit("meow.mp3", "audio")} />
      <VideoResult result={hit("clip.mp4", "video")} />
    </>,
  );
  const audio = container.querySelector("audio")!;
  const video = container.querySelector("video")!;
  expect(audio).toHaveAttribute("controls");
  expect(audio).toHaveAttribute("src", "https://bucket.example/meow.mp3");
  expect(video).toHaveAttribute("controls");
  expect(video).toHaveAttribute("preload", "metadata");
  expect(video).toHaveAttribute("src", "https://bucket.example/clip.mp4");
  expect(screen.getByText(/meow.mp3/)).toBeInTheDocument();
});

test("gallery thumbnails use preview URLs and enlarge on click", async () => {
  render(<ImageGallery results={[hit("a.png", "image"), hit("b.png", "image")]} />);
  expect(screen.getByAltText("a.png")).toHaveAttribute("src", "https://bucket.example/a.png");
  await userEvent.click(screen.getByRole("button", { name: /enlarge a.png/i }));
  const dialog = screen.getByRole("dialog", { name: "a.png" });
  expect(dialog).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Close" }));
  expect(screen.queryByRole("dialog")).toBeNull();
});
