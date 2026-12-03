"""Live threshold calibration (needs backend/.env). Run from backend/:

    python scripts/calibrate_thresholds.py [--media-dir DIR]

Always runs the text-to-text calibration. With --media-dir it also embeds real files named
``cat*.{png,jpg,webp,mp3,wav,mp4}`` (related) and ``other*.*`` (unrelated) to measure
text-to-media scores. Scores printed are (1 + cosine) / 2, the Atlas cosine score formula.
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import load_settings  # noqa: E402
from app.limits import MIME_FOR_EXTENSION  # noqa: E402
from app.services.embedding import EmbeddingService, build_gemini_client  # noqa: E402

CAT_DOCS = {
    "cats.txt": "Cats are small domestic felines. A cat sleeps most of the day, purrs when content, "
    "chases mice and grooms its fur. Kittens play with string and climb curtains.",
    "kitten.txt": "The kitten curled up on the sofa. Our tabby cat loves to nap in the sun and "
    "meow for food.",
}
OTHER_DOCS = {
    "tax.txt": "Corporate tax filings are due quarterly. Deductions for depreciation reduce taxable income "
    "and accountants reconcile ledgers before the audit.",
    "rockets.txt": "The rocket's second stage ignited at altitude, and the orbital insertion burn raised the "
    "satellite into a geostationary transfer orbit.",
}
RELATED_QUERIES = ["Show me cats", "pictures of kittens", "what do cats do all day"]
UNRELATED_QUERIES = ["quarterly corporate tax deadlines", "how do rockets reach orbit", "pasta recipe"]


def score(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    return (1 + dot / (na * nb)) / 2


def suggest_threshold(related: list[float], unrelated: list[float]) -> float | None:
    """Midpoint of the gap between the best unrelated and the worst related score.

    Returns None when the two groups overlap (no threshold separates them).
    """
    if not related or not unrelated:
        return None
    lo, hi = max(unrelated), min(related)
    if hi <= lo:
        return None
    return round((lo + hi) / 2, 3)


def is_related(name: str) -> bool:
    """Cat-related files: the name mentions cat, kitten, purr or meow (case-insensitive)."""
    lowered = name.lower()
    return any(w in lowered for w in ("cat", "kitten", "purr", "meow"))


def summary(label: str, values: list[float]) -> str:
    return f"{label:<28} n={len(values):<2} min={min(values):.3f} max={max(values):.3f}"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--media-dir", type=Path)
    args = parser.parse_args()
    settings = load_settings()
    emb = EmbeddingService(build_gemini_client(settings))

    docs = {n: emb.embed_text_document(n, t) for n, t in {**CAT_DOCS, **OTHER_DOCS}.items()}
    related: list[float] = []
    unrelated: list[float] = []
    for q in RELATED_QUERIES + UNRELATED_QUERIES:
        qv = emb.embed_text_query(q)
        for name, dv in docs.items():
            s = score(qv, dv)
            is_rel = (q in RELATED_QUERIES) == (name in CAT_DOCS)
            if q in RELATED_QUERIES and name in CAT_DOCS:
                related.append(s)
            elif q in RELATED_QUERIES or name in CAT_DOCS:
                unrelated.append(s)
            print(f"  {'REL ' if is_rel and q in RELATED_QUERIES else 'UNREL'} {s:.3f}  {q!r} vs {name}")
    print(summary("text query -> related text", related))
    print(summary("text query -> unrelated text", unrelated))
    print("suggested TEXT threshold:", suggest_threshold(related, unrelated))

    if args.media_dir:
        by_kind: dict[str, tuple[list[float], list[float]]] = {}
        qvs = {q: emb.embed_text_query(q) for q in RELATED_QUERIES[:2]}
        for path in sorted(args.media_dir.iterdir()):
            mime = MIME_FOR_EXTENSION.get(path.suffix.lower())
            kind = mime.split("/")[0] if mime else ""
            if kind not in ("image", "audio", "video") or "synthetic" in path.name:
                continue  # synthetic tones are smoke-test files, not semantic audio
            rel, unrel = by_kind.setdefault(kind, ([], []))
            mv = emb.embed_media(path.read_bytes(), mime or "")
            for q, qv in qvs.items():
                s = score(qv, mv)
                (rel if is_related(path.name) else unrel).append(s)
                print(f"  {'REL ' if is_related(path.name) else 'UNREL'} {s:.3f}  {q!r} vs {path.name}")
        for kind, (rel, unrel) in by_kind.items():
            if rel and unrel:
                print(summary(f"text query -> related {kind}", rel))
                print(summary(f"text query -> unrelated {kind}", unrel))
                print(f"suggested {kind.upper()} threshold:", suggest_threshold(rel, unrel))
            else:
                print(f"{kind}: need both cat* and other* files to calibrate")
    else:
        print("No --media-dir given: media thresholds not calibrated (defaults kept).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
