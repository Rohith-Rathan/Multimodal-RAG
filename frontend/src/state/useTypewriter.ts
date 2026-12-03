import { useEffect, useState } from "react";

// A "[filename]" citation is one token so a half-typed citation never flashes on screen.
const TOKEN = /\[[^[\]\n]{1,200}\]|\s+|[^\s[]+|\[/g;
const TICK_MS = 16;
const TOKENS_PER_TICK = 2;

function reducedMotion(): boolean {
  return typeof window !== "undefined" && typeof window.matchMedia === "function"
    ? window.matchMedia("(prefers-reduced-motion: reduce)").matches
    : false;
}

/** Reveals `text` progressively (a streaming effect). Returns the visible text and whether it is complete. */
export function useTypewriter(text: string, enabled: boolean, onTick?: () => void) {
  const instant = !enabled || reducedMotion();
  const [count, setCount] = useState(0);
  const tokens = text.match(TOKEN) ?? [];

  useEffect(() => {
    if (instant) return;
    const total = (text.match(TOKEN) ?? []).length;
    const id = window.setInterval(() => {
      setCount((c) => {
        const next = Math.min(total, c + TOKENS_PER_TICK);
        if (next >= total) window.clearInterval(id);
        return next;
      });
      onTick?.();
    }, TICK_MS);
    return () => window.clearInterval(id);
  }, [text, instant, onTick]);

  if (instant) return { visible: text, done: true };
  const shown = Math.min(count, tokens.length);
  return { visible: tokens.slice(0, shown).join(""), done: shown >= tokens.length };
}
