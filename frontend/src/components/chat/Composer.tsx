import { useRef, useState, type DragEvent, type FormEvent, type KeyboardEvent } from "react";
import { allowedExtensions, validateFile } from "../../validation/fileRules";
import ErrorBanner from "../results/ErrorBanner";
import AttachmentChip from "./AttachmentChip";

export default function Composer({
  pending,
  onSend,
}: {
  pending: boolean;
  onSend: (text: string, file?: File) => void;
}) {
  const [text, setText] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [error, setError] = useState<string | null>(null);
  const picker = useRef<HTMLInputElement>(null);

  const attach = async (candidate: File | undefined) => {
    if (!candidate) return;
    // Same rules as uploads, except the per-type count: an attachment is never stored.
    const result = await validateFile(candidate, { ignoreCount: true });
    if (!result.ok) {
      setError(result.message);
      return;
    }
    setError(null);
    setFile(candidate);
  };

  const canSend = !pending && (text.trim().length > 0 || file !== null);
  const submit = (e?: FormEvent) => {
    e?.preventDefault();
    if (!canSend) return;
    onSend(text, file ?? undefined);
    setText("");
    setFile(null);
    setError(null);
  };
  const onKey = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey) submit(e);
  };
  const onDrop = (e: DragEvent) => {
    e.preventDefault();
    void attach(e.dataTransfer.files[0]);
  };

  return (
    <form className="composer" onSubmit={submit} onDragOver={(e) => e.preventDefault()} onDrop={onDrop}>
      {error && <ErrorBanner message={error} />}
      {file && <AttachmentChip file={file} onRemove={() => setFile(null)} />}
      <div className="composer-row">
        <button type="button" className="icon-button" aria-label="Attach a file" onClick={() => picker.current?.click()}>
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M12 5v14M5 12h14" /></svg>
        </button>
        <input
          ref={picker}
          type="file"
          hidden
          data-testid="attach-input"
          accept={allowedExtensions().join(",")}
          onChange={(e) => {
            void attach(e.target.files?.[0]);
            e.target.value = "";
          }}
        />
        <textarea
          value={text}
          rows={1}
          maxLength={1000}
          placeholder="Ask about your files, or attach one"
          aria-label="Message"
          onChange={(e) => {
            setText(e.target.value);
            e.target.style.height = "auto";
            e.target.style.height = `${Math.min(e.target.scrollHeight, 200)}px`;
          }}
          onKeyDown={onKey}
        />
        <button type="submit" className="send-button" aria-label="Send" disabled={!canSend}>
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M12 19V5M5 12l7-7 7 7" /></svg>
        </button>
      </div>
    </form>
  );
}
