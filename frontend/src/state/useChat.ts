import { useCallback, useRef, useState } from "react";
import { sendChat, sendChatFile } from "../api/chat";
import type { ChatResponse } from "../api/types";

export interface ChatMessage {
  id: number;
  role: "user" | "assistant";
  text?: string;
  attachment?: { name: string; previewUrl?: string; kind: string };
  response?: ChatResponse;
  error?: string;
  pending?: boolean;
  /** True when the answer just arrived, so the UI plays the typing effect once. */
  fresh?: boolean;
  /** For assistant messages: the user message this answers (used by retry). */
  replyTo?: number;
}

interface SentInput {
  text: string;
  file?: File;
}

export function useChat() {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const nextId = useRef(1);
  const inputs = useRef(new Map<number, SentInput>());
  const controller = useRef<AbortController | null>(null);
  const pending = messages.some((m) => m.pending);

  const run = useCallback(async (userId: number, assistantId: number, input: SentInput) => {
    controller.current?.abort(); // a new send cancels any request still in flight
    const ctl = new AbortController();
    controller.current = ctl;
    const patch = (p: Partial<ChatMessage>) =>
      setMessages((ms) => ms.map((m) => (m.id === assistantId ? { ...m, ...p } : m)));
    try {
      const response = input.file
        ? await sendChatFile(input.file, input.text || null, ctl.signal)
        : await sendChat(input.text, ctl.signal);
      patch({ pending: false, response, error: undefined, fresh: true });
    } catch (e) {
      if (e instanceof DOMException && e.name === "AbortError") {
        patch({ pending: false, error: "Cancelled." });
        return;
      }
      patch({ pending: false, error: e instanceof Error ? e.message : "Something went wrong." });
    }
    void userId;
  }, []);

  const send = useCallback(
    (text: string, file?: File) => {
      const trimmed = text.trim();
      if (!trimmed && !file) return;
      const userId = nextId.current++;
      const assistantId = nextId.current++;
      inputs.current.set(userId, { text: trimmed, file });
      const attachment = file
        ? {
            name: file.name,
            kind: file.type || "",
            previewUrl: file.type.startsWith("image/") ? URL.createObjectURL(file) : undefined,
          }
        : undefined;
      setMessages((ms) => [
        ...ms.map((m) => (m.pending ? { ...m, pending: false, error: "Cancelled." } : m)),
        { id: userId, role: "user", text: trimmed || undefined, attachment },
        { id: assistantId, role: "assistant", pending: true, replyTo: userId },
      ]);
      void run(userId, assistantId, { text: trimmed, file });
    },
    [run],
  );

  const retry = useCallback(
    (assistantId: number) => {
      const target = messages.find((m) => m.id === assistantId);
      const input = target?.replyTo !== undefined ? inputs.current.get(target.replyTo) : undefined;
      if (!target || !input || target.replyTo === undefined) return;
      setMessages((ms) => ms.map((m) => (m.id === assistantId ? { ...m, pending: true, error: undefined } : m)));
      void run(target.replyTo, assistantId, input);
    },
    [messages, run],
  );

  const reset = useCallback(() => {
    controller.current?.abort();
    inputs.current.clear();
    setMessages((ms) => {
      ms.forEach((m) => m.attachment?.previewUrl && URL.revokeObjectURL(m.attachment.previewUrl));
      return [];
    });
  }, []);

  return { messages, pending, send, retry, reset };
}
