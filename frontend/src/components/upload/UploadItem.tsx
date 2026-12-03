import type { UploadItem as Item } from "../../state/useUploadQueue";

const LABEL: Record<Item["status"], string> = {
  validating: "Checking…",
  queued: "Waiting…",
  uploading: "Uploading…",
  processing: "Processing…",
  ready: "Ready",
  failed: "Failed",
};

export default function UploadItem({ item, onRetry }: { item: Item; onRetry: (id: number) => void }) {
  return (
    <li className={`upload-item ${item.status}`}>
      <span className="file-name" title={item.file.name}>{item.file.name}</span>
      <span className="status">{LABEL[item.status]}</span>
      {item.error && <p className="error-text" role="alert">{item.error}</p>}
      {item.status === "failed" && (
        <button type="button" onClick={() => onRetry(item.id)}>Retry</button>
      )}
    </li>
  );
}
