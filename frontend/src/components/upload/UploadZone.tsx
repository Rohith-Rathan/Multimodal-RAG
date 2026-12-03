import { useRef, useState, type DragEvent } from "react";
import { allowedExtensions } from "../../validation/fileRules";

export default function UploadZone({ onFiles }: { onFiles: (files: File[]) => void }) {
  const input = useRef<HTMLInputElement>(null);
  const [over, setOver] = useState(false);

  const drop = (e: DragEvent) => {
    e.preventDefault();
    setOver(false);
    const files = Array.from(e.dataTransfer.files);
    if (files.length) onFiles(files);
  };

  return (
    <div
      className={`upload-zone${over ? " over" : ""}`}
      data-testid="upload-zone"
      onDragOver={(e) => {
        e.preventDefault();
        setOver(true);
      }}
      onDragLeave={() => setOver(false)}
      onDrop={drop}
    >
      <p>Drag files here or</p>
      <button type="button" onClick={() => input.current?.click()}>Choose files</button>
      <input
        ref={input}
        type="file"
        multiple
        hidden
        data-testid="file-input"
        accept={allowedExtensions().join(",")}
        onChange={(e) => {
          const files = Array.from(e.target.files ?? []);
          if (files.length) onFiles(files);
          e.target.value = "";
        }}
      />
      <p className="hint">TXT, PDF, PNG/JPG/WebP, MP3/WAV, MP4</p>
    </div>
  );
}
