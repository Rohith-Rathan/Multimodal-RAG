import { request } from "./client";
import type { ChatResponse } from "./types";

export const sendChat = (message: string, signal?: AbortSignal) =>
  request<ChatResponse>("/api/chat", { json: { message }, signal });

/** Chat with an attached query file (multipart). The file is never added to the library. */
export function sendChatFile(file: File, message: string | null, signal?: AbortSignal) {
  const form = new FormData();
  form.append("file", file);
  if (message) form.append("message", message);
  return request<ChatResponse>("/api/chat/file", { form, signal });
}
