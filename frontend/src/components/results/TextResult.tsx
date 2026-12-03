import type { SearchResult } from "../../api/types";

export default function TextResult({ result }: { result: SearchResult }) {
  return (
    <article className="text-result">
      <header>
        <a href={result.preview_url} target="_blank" rel="noreferrer">{result.filename}</a>
        <span className="score" title="Similarity to your search">{Math.round(result.score * 100)}%</span>
      </header>
      {result.excerpt && <blockquote>{result.excerpt}</blockquote>}
    </article>
  );
}
