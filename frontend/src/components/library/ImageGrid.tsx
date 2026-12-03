import { useState } from "react";
import type { FileRecord } from "../../api/types";

function Thumb({ file }: { file: FileRecord }) {
  const [broken, setBroken] = useState(false);
  if (broken) return <span className="thumb thumb-broken" title={file.filename}>Image unavailable</span>;
  return (
    <img className="thumb" src={file.s3_url} alt={file.filename} title={file.filename} loading="lazy" onError={() => setBroken(true)} />
  );
}

export default function ImageGrid({ files }: { files: FileRecord[] }) {
  return (
    <div className="image-grid" role="list">
      {files.map((f) => (
        <div role="listitem" key={f.file_id}>
          <Thumb file={f} />
        </div>
      ))}
    </div>
  );
}
