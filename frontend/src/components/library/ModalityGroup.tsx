import type { FileRecord, Modality } from "../../api/types";
import { LIMITS } from "../../limits";
import FileRow from "./FileRow";
import ImageGrid from "./ImageGrid";

const TITLES: Record<Modality, string> = { text: "Text", pdf: "PDF", image: "Images", audio: "Audio", video: "Video" };

export default function ModalityGroup({ modality, files }: { modality: Modality; files: FileRecord[] }) {
  return (
    <section className="group" aria-label={TITLES[modality]}>
      <h3>
        {TITLES[modality]} <span className="count">{files.length}/{LIMITS[modality].maxFiles}</span>
      </h3>
      {files.length === 0 ? (
        <p className="empty-group">Nothing uploaded yet.</p>
      ) : modality === "image" ? (
        <ImageGrid files={files} />
      ) : (
        <ul className="file-list">
          {files.map((f) => (
            <FileRow key={f.file_id} file={f} />
          ))}
        </ul>
      )}
    </section>
  );
}
