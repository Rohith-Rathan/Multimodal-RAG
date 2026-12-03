import { useEffect, useRef } from "react";
import type { ChatMessage } from "../../state/useChat";
import ErrorBanner from "../results/ErrorBanner";
import ResultList from "../results/ResultList";

export default function MessageList({ messages, onRetry }: { messages: ChatMessage[]; onRetry: (id: number) => void }) {
  const end = useRef<HTMLDivElement>(null);
  useEffect(() => {
    end.current?.scrollIntoView?.({ block: "end" });
  }, [messages]);

  if (messages.length === 0) {
    return <p className="hint chat-empty">Ask a question, for example “Show me cats”, or attach an image to find similar content.</p>;
  }
  return (
    <div className="messages" aria-live="polite">
      {messages.map((m) =>
        m.role === "user" ? (
          <div key={m.id} className="bubble user">
            {m.attachment && (
              <div className="attachment">
                {m.attachment.previewUrl ? <img src={m.attachment.previewUrl} alt={m.attachment.name} /> : null}
                <span>{m.attachment.name}</span>
              </div>
            )}
            {m.text && <p>{m.text}</p>}
          </div>
        ) : (
          <div key={m.id} className="bubble assistant">
            {m.pending && <p className="searching">Searching…</p>}
            {m.error && !m.pending && <ErrorBanner message={m.error} onRetry={() => onRetry(m.id)} />}
            {m.response && !m.pending && <ResultList response={m.response} />}
          </div>
        ),
      )}
      <div ref={end} />
    </div>
  );
}
