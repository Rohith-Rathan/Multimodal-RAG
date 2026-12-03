import { render, screen } from "@testing-library/react";
import App from "../src/App";

vi.mock("../src/api/files", () => ({
  listFiles: vi.fn().mockResolvedValue({ groups: {}, limits: {} }),
  uploadFile: vi.fn(),
}));

test("renders the app title", async () => {
  render(<App />);
  expect(screen.getByRole("heading", { name: /multimodal rag/i })).toBeInTheDocument();
  expect(await screen.findByText(/library is empty/i)).toBeInTheDocument();
});
