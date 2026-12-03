import type { ChatResponse, FileRecord, Modality, SearchResult } from "../src/api/types";

/** A File with a chosen size without allocating that many bytes. */
export function fileOf(name: string, size: number, type = ""): File {
  const f = new File([new Uint8Array(Math.min(size, 16))], name, { type });
  Object.defineProperty(f, "size", { value: size });
  return f;
}

export function record(name: string, modality: Modality, id = name): FileRecord {
  return {
    file_id: id,
    filename: name,
    modality,
    mime_type: "x/y",
    size_bytes: 1024,
    s3_url: `https://bucket.example/${id}`,
    status: "ready",
    chunk_count: 1,
    uploaded_at: "2026-12-03T00:00:00Z",
    expires_at: "2026-12-10T00:00:00Z",
  };
}

export function hit(name: string, modality: Modality, extra: Partial<SearchResult> = {}): SearchResult {
  return { file_id: name, filename: name, modality, score: 0.9, preview_url: `https://bucket.example/${name}`, ...extra };
}

export const emptyChat = (over: Partial<ChatResponse> = {}): ChatResponse => ({
  text_results: [],
  media_results: [],
  ...over,
});
