import type { SearchResult } from "../../api/types";

export default function VideoResult({ result }: { result: SearchResult }) {
  return (
    <figure className="media-result">
      <figcaption>{result.filename} · {Math.round(result.score * 100)}%</figcaption>
      <video controls preload="metadata" src={result.preview_url} />
    </figure>
  );
}
