import { useState } from "react";
import type { SearchResult } from "../../api/types";

export default function ImageGallery({ results }: { results: SearchResult[] }) {
  const [open, setOpen] = useState<SearchResult | null>(null);
  if (results.length === 0) return null;
  return (
    <>
      <div className="gallery" role="list">
        {results.map((r) => (
          <figure key={r.file_id} role="listitem">
            <button type="button" className="thumb-button" aria-label={`Enlarge ${r.filename}`} onClick={() => setOpen(r)}>
              <img src={r.preview_url} alt={r.filename} loading="lazy" />
            </button>
            <figcaption>
              <span className="fname">{r.filename}</span>
              <span className="score" title="Similarity to your search">{Math.round(r.score * 100)}%</span>
            </figcaption>
          </figure>
        ))}
      </div>
      {open && (
        <div className="lightbox" role="dialog" aria-label={open.filename} onClick={() => setOpen(null)}>
          <img src={open.preview_url} alt={open.filename} />
          <button type="button" onClick={() => setOpen(null)}>Close</button>
        </div>
      )}
    </>
  );
}
