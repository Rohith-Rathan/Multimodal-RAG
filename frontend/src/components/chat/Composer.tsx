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
        <button type="button" aria-label="Attach a file" onClick={() => picker.current?.click()}>📎</button>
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
          placeholder="Ask about your files, or attach one to find similar content"
          aria-label="Message"
          onChange={(e) => setText(e.target.value)}
          onKeyDown={onKey}
        />
        <button type="submit" disabled={!canSend}>Send</button>
      </div>
    </form>
  );
}
