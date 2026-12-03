export default function AttachmentChip({ file, onRemove }: { file: File; onRemove: () => void }) {
  return (
    <span className="chip">
      <span className="file-name" title={file.name}>{file.name}</span>
      <button type="button" aria-label={`Remove ${file.name}`} onClick={onRemove}>×</button>
    </span>
  );
}
