import type { SearchResult } from "../../api/types";

export default function VideoResult({ result }: { result: SearchResult }) {
  return (
    <figure className="media-result">
      <figcaption>
        <span className="fname">{result.filename}</span>
        <span className="score" title="Similarity to your search">{Math.round(result.score * 100)}%</span>
      </figcaption>
      <video controls preload="metadata" src={result.preview_url} />
    </figure>
  );
}
