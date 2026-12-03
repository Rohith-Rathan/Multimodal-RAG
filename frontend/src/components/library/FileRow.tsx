import type { FileRecord } from "../../api/types";
import { formatMb } from "../../validation/fileRules";

export default function FileRow({ file }: { file: FileRecord }) {
  return (
    <li className="file-row" title={file.filename}>
      <span className="file-name">{file.filename}</span>
      <span className="file-meta">{formatMb(file.size_bytes)}</span>
    </li>
  );
}
