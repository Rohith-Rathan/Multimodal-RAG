import { request } from "./client";
import type { SearchResponse } from "./types";

export const searchText = (query: string, signal?: AbortSignal) =>
  request<SearchResponse>("/api/search", { json: { query }, signal });

export function searchFile(file: File, signal?: AbortSignal) {
  const form = new FormData();
  form.append("file", file);
  return request<SearchResponse>("/api/search/file", { form, signal });
}
