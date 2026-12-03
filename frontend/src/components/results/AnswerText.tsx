import { Fragment, type ReactNode } from "react";

export type CitationSource = { filename: string; url?: string };

const CITATION = /\[([^[\]\n]{1,200})\]/g;

/** Replaces "[filename]" with a numbered pill (ChatGPT style); unknown names stay as plain text. */
function inline(text: string, sources: CitationSource[], keyBase: string): ReactNode[] {
  const out: ReactNode[] = [];
  let last = 0;
  let i = 0;
  for (const match of text.matchAll(CITATION)) {
    const index = sources.findIndex((s) => s.filename === match[1].trim());
    if (index < 0) continue;
    if (match.index! > last) out.push(text.slice(last, match.index));
    const source = sources[index];
    const label = `Source ${index + 1}: ${source.filename}`;
    const pill = source.url ? (
      <a key={`${keyBase}-${i++}`} className="cite" href={source.url} target="_blank" rel="noreferrer" title={source.filename} aria-label={label}>
        {index + 1}
      </a>
    ) : (
      <span key={`${keyBase}-${i++}`} className="cite" title={source.filename} aria-label={label}>
        {index + 1}
      </span>
    );
    out.push(pill);
    last = match.index! + match[0].length;
  }
  if (last < text.length) out.push(text.slice(last));
  return out;
}

/** Paragraphs and "- " bullet lists, with citation pills. No raw HTML is ever injected. */
export default function AnswerText({ text, sources }: { text: string; sources: CitationSource[] }) {
  const blocks: ReactNode[] = [];
  let bullets: string[] = [];
  const flush = (key: number) => {
    if (bullets.length === 0) return;
    const items = bullets;
    blocks.push(
      <ul key={`ul-${key}`}>
        {items.map((b, n) => (
          <li key={n}>{inline(b, sources, `l${key}-${n}`)}</li>
        ))}
      </ul>,
    );
    bullets = [];
  };
  text.split("\n").forEach((raw, n) => {
    const line = raw.trim();
    const bullet = /^[-*•]\s+(.*)$/.exec(line);
    if (bullet) {
      bullets.push(bullet[1]);
      return;
    }
    flush(n);
    if (line) blocks.push(<p key={`p-${n}`}>{inline(line, sources, `p${n}`)}</p>);
  });
  flush(text.length);
  return <div className="answer-text">{blocks.map((b, n) => <Fragment key={n}>{b}</Fragment>)}</div>;
}
