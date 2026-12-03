import { useCallback, useEffect, useRef } from "react";
import type { ChatMessage } from "../../state/useChat";
import ErrorBanner from "../results/ErrorBanner";
import ResultList from "../results/ResultList";

export default function MessageList({ messages, onRetry, onSuggest }: { messages: ChatMessage[]; onRetry: (id: number) => void; onSuggest?: (text: string) => void }) {
  const end = useRef<HTMLDivElement>(null);
  useEffect(() => {
    end.current?.scrollIntoView?.({ block: "end" });
  }, [messages]);

  const follow = useCallback(() => end.current?.scrollIntoView?.({ block: "end" }), []);

  if (messages.length === 0) {
    return (
      <div className="chat-empty">
        <h2>What would you like to find?</h2>
        <p className="hint">Ask a question, for example “Show me cats”, or attach an image to find similar content.</p>
        {onSuggest && (
          <div className="suggestions">
            {["Show me cats", "Summarize my documents"].map((s) => (
              <button key={s} type="button" className="suggestion" onClick={() => onSuggest(s)}>{s}</button>
            ))}
          </div>
        )}
      </div>
    );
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
            {m.pending && <p className="searching">Searching<span className="dots" aria-hidden="true"><i /><i /><i /></span><span className="sr-only">…</span></p>}
            {m.error && !m.pending && <ErrorBanner message={m.error} onRetry={() => onRetry(m.id)} />}
            {m.response && !m.pending && <ResultList response={m.response} animate={m.fresh} onProgress={follow} />}
          </div>
        ),
      )}
      <div ref={end} />
    </div>
  );
}
