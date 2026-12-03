import type { SearchResult } from "../../api/types";

export default function AudioResult({ result }: { result: SearchResult }) {
  return (
    <figure className="media-result">
      <figcaption>{result.filename} · {Math.round(result.score * 100)}%</figcaption>
      <audio controls preload="metadata" src={result.preview_url} />
    </figure>
  );
}
