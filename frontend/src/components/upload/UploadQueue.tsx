import type { UploadItem as Item } from "../../state/useUploadQueue";
import UploadItem from "./UploadItem";

export default function UploadQueue({
  items,
  onRetry,
  onClear,
}: {
  items: Item[];
  onRetry: (id: number) => void;
  onClear: () => void;
}) {
  if (items.length === 0) return null;
  const finished = items.some((i) => i.status === "ready" || i.status === "failed");
  return (
    <div className="upload-queue">
      <ul>
        {items.map((i) => (
          <UploadItem key={i.id} item={i} onRetry={onRetry} />
        ))}
      </ul>
      {finished && (
        <button type="button" className="link" onClick={onClear}>Clear finished</button>
      )}
    </div>
  );
}
