import { request } from "./client";
import type { FileRecord, LibraryResponse } from "./types";

export const listFiles = (signal?: AbortSignal) => request<LibraryResponse>("/api/files", { signal });

export const getFile = (id: string, signal?: AbortSignal) =>
  request<FileRecord>(`/api/files/${encodeURIComponent(id)}`, { signal });

export function uploadFile(file: File, signal?: AbortSignal): Promise<FileRecord> {
  const form = new FormData();
  form.append("file", file);
  return request<FileRecord>("/api/files", { form, signal });
}
