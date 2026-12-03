# Technical Clarification Research: Multimodal RAG App

**Date**: 2026-12-03 | **Feature**: [spec.md](spec.md)

Evidence labels: **[Doc]** read in official documentation this session; **[Conflict]** official sources disagree; **[Unverified]** not found in official docs, must be tested or confirmed before relying on it; **[Convention]** widely used practice, not a provider guarantee.

## 1. Gemini Embedding 2

### 1.1 Modality support and request format
- **Ambiguity**: Does `gemini-embedding-2` really accept all five inputs directly?
- **Facts [Doc]**: Model `gemini-embedding-2` (stable) accepts text, image, video, audio and PDF and maps them into "a single unified embedding space". SDK pattern: `from google import genai`, `from google.genai import types`, `client.models.embed_content(model="gemini-embedding-2", contents=...)`. Media is passed as `types.Part.from_bytes(data=..., mime_type=...)` (inline) or via the Files API. Result vector: `result.embeddings[0].values`.
- **Decision**: Use `embed_content` with inline `Part.from_bytes` for image/audio/video (files are small, ≤20 MB). Text chunks as plain strings.
- **Impact**: One embedding client wrapper; MIME types come from server-side content detection, not from the browser.

### 1.2 768 dimensions
- **Facts [Doc]**: `config=types.EmbedContentConfig(output_dimensionality=768)`. Range 128-3072, recommended 768/1536/3072, default 3072. Truncated outputs are auto-normalized by `gemini-embedding-2` (unlike `gemini-embedding-001`).
- **Decision**: Always pass `output_dimensionality=768`; no manual normalization needed; assert `len(vector) == 768` on every response.
- **Impact**: Index `numDimensions` = 768. Never mix with `gemini-embedding-001` vectors (documented as incompatible).

### 1.3 Input limits vs. product limits
| Modality | Provider limit [Doc] | Product limit | Verdict |
|---|---|---|---|
| Text | 8,192 tokens, shared across modalities, silently truncated | 500-word chunks (~650-750 tokens) | OK |
| Image | max 6 per request; PNG, JPEG listed | 5 MB, one per request | OK. **WebP [Conflict]**: one official page lists only PNG/JPEG, a Google Cloud summary lists WebP |
| Audio | max 180 s; MP3, WAV | 60 s | OK. Docs say "optimized for speech" (non-speech sounds may retrieve less well) [Doc]/[Unverified effect] |
| Video | max 120 s; MP4/MOV; H264/H265/AV1/VP9; audio track not processed | 30 s | OK on length. **Frames [Conflict]**: Google AI Studio page says max 32 frames (1 fps up to 32 s, otherwise uniformly sampled); a Google Cloud (Vertex) summary says up to 120 frames at 1 fps. 30 s at 1 fps = 30 frames, within both |
| PDF | 1 file, 6 pages per request; 258 visual tokens/page | 50 pages | Not applicable: product extracts text and embeds text chunks (FR-010), so the 6-page native limit is not used |
| File/inline size | not stated | 20 MB max | **[Unverified]** |

- **Decision**: (a) Keep product limits (all are stricter than provider limits). (b) Reject video codecs outside H264/H265/AV1/VP9 with a clear message. (c) For WebP, convert to PNG server-side before embedding (keeps the original WebP in S3) unless a live test shows WebP is accepted directly. (d) Because truncation is silent, log token usage during testing and run a 30 s video and 60 s audio fixture to confirm they are not truncated.
- **Impact**: Adds an image-conversion step and a codec check to the processing module; adds a fixtures-based verification task.

### 1.4 One vector or many for a video
- **Facts [Doc]**: Several parts in one `contents` list return **one aggregated embedding**; separate `Content` objects return one embedding each. The docs never state in words that a video yields one vector; the example reads `embeddings[0]`.
- **Decision**: Treat as one vector per video (and per image, audio) and assert `len(embeddings) == 1`; fail processing if not.
- **Impact**: Matches the "one record per media file" data model. Long-video chunking is out of scope (30 s cap).

### 1.5 Shared space and task configuration
- **Facts [Doc]**: Shared cross-modal space. **`task_type` is NOT supported** on `gemini-embedding-2`; the task is expressed as text in the prompt. Search formats: query `task: search result | query: {content}`; document `title: {title} | text: {content}` (`title: none` if absent). For multimodal inputs, the text portion should NOT carry a task instruction. No cross-modal score ranges or thresholds are published.
- **Decision**:
  - Text-chunk documents: `title: <filename> | text: <chunk>`.
  - Text queries: `task: search result | query: <user text>`.
  - Image/audio/video documents and file-attachment queries: raw media part, no prefix.
  - A text query is embedded with the prefix and compared against media vectors that have none; this pairing is not documented as tuned, so it must be validated with the "Show me cats" test (TV-03).
- **Impact**: Embedding module needs three input builders (text-document, text-query, media). Spec FR-014 is refined accordingly.

### 1.6 SDK and versions
- **Facts**: SDK import path and method are documented [Doc]. Package name, minimum and latest versions are **not stated** in the pages read.
- **Decision**: Package is `google-genai` [Convention, matches the import path]; the plan phase MUST read the package index page and pin the exact version in the lockfile.

## 2. MongoDB Atlas

- **Index [Doc]**: `type: vector`, `path`, `numDimensions: 768`, `similarity: cosine`. Fields used for pre-filtering must be declared as `filter` fields in the same index. `$vectorSearch` must be the first stage; `limit` and `numCandidates` required; docs advise `numCandidates` at least 20x `limit`. MongoDB notes that with normalized vectors cosine and dotProduct are near-identical.
- **Common field across modalities**: all records, regardless of modality, store the vector in one field (`embedding`), one index, with a `modality` filter field. No per-modality collection needed.
- **Threshold [Doc]**: No pre-filter threshold; project `{$meta: "vectorSearchScore"}` and `$match` on score afterwards. Scores are 0-1. The exact cosine score formula (believed to be (1+cos)/2) is **[Unverified]**: confirm during planning, since it determines threshold values.
- **Decision**: Index filter fields: `status`, `modality`, `expires_at`. Query pre-filters `status == "ready"` and `expires_at > now`. Threshold stored per modality in config (text, image, audio, video) because cross-modal score ranges are unpublished (TV-04).
- **Grouping chunks by file**: after `$vectorSearch` + score `$match`, `$group` by `file_id` keeping the max score and best chunk, then `$lookup`/second query for file metadata. Fetch `limit` larger than the displayed K (e.g. 3x) so one big document cannot crowd out others.
- **TTL [Doc]**: TTL index on a single date field with `expireAfterSeconds: 0` and a per-document `expires_at`. Expiry runs in a background thread, so removal is approximate; the field must be a real date. 
- **Decision**: Search MUST also filter `expires_at > now` (pre-filter) so lag never exposes expired items.
- **Data model (resolves spec FR-015/FR-016)**: two collections:
  - `files`: one document per original file (file_id, filename, modality, mime_type, size, s3_url, uploaded_at, expires_at, status, chunk_count, error). TTL index on `expires_at`.
  - `chunks`: one document per embedding (file_id, modality, chunk_index, text, embedding, status denormalized as needed, expires_at). Same TTL index and the vector index.
  - Sidebar reads only `files`; file counts count only `files` with non-failed status and unexpired. This guarantees each file appears once and chunks are never counted.
- **Cap race**: insert the `files` document as "processing" first, then re-count; if over 20, delete this document and reject. Simple and avoids needing transactions.
- **Impact**: Both collections need identical expiry; chunk deletions follow by their own TTL. A file whose chunks were partially written is excluded because the file's status is not "ready" and chunks carry the same status filter.

## 3. AWS S3

- **put_object [Doc/Convention]**: `put_object(Bucket, Key, Body, ContentType=...)` without `ACL`. The default for new buckets is Bucket Owner Enforced (ACLs disabled), where sending an ACL can fail; hence the "never pass ACL" rule is consistent.
- **Public URL**: `https://alumnx-rag-demo-media.s3.ap-south-1.amazonaws.com/<key>`. **[Unverified]** that this is the "prescribed" format from the assignment; use the format given in the assignment materials if different.
- **Public read [Doc]**: Public access is given by a bucket policy granting `s3:GetObject` on the prefix and Block Public Access being relaxed, set by the bucket owner, not by the application. The app cannot grant it, so a check that a freshly uploaded object is fetchable without credentials is required (TV-06).
- **ContentType**: set from server-detected MIME type, so browsers render images and play media inline.
- **Restricted prefix**: the key is always built server-side from the configured prefix plus a random id (UUID4) plus a whitelist-mapped extension; user filename never enters the key.
- **Expiration without delete/list permissions [Convention, standard S3 feature]**: a bucket lifecycle rule (Expiration, 7 days, filtered by prefix `rag-demo/<your-name>/`) is configured by the bucket owner/operator; it runs inside S3 and needs no permissions from the app's credentials. S3 rounds expiration to the next midnight UTC, so objects may live slightly over seven days; the spec's "seven days" is therefore a minimum for S3 and an exact target for the database. The AWS lifecycle pages were not retrieved this session; the plan phase must confirm the rule semantics and whether the operator can apply it. If it cannot be applied, the deliverable must state this limitation rather than claiming object expiry.
- **Orphan handling**: since the app cannot delete, failed ingests leave objects that only lifecycle expiry removes; acceptable and documented.

## 4. Anthropic Claude

- **Availability [Doc]**: `claude-haiku-5-5` exists (docs page "Claude Haiku 5.5"), released 2026-10-07, 1M-token context, 128K max output, text and image input, text output, adaptive thinking with default effort "medium". Also on Bedrock, Google Cloud and Foundry.
- **Not read this session**: required request parameters, effort/thinking controls, rate limits. The plan phase MUST read the Haiku 5.5 overview and Messages API pages before writing the client.
- **Retrieved text to Claude**: system prompt states: answer only from the provided sources; cite filename in brackets after each claim; if sources are insufficient say so. User turn contains the question plus numbered source blocks, each with file_id-based label, filename, chunk index and text, delimited so retrieved content is treated as data (prompt-injection guard: documents may contain instructions that must be ignored).
- **Attribution**: the answer cites `[filename]`; the UI shows the source list from the retrieval result (not parsed from the model output), so citations can be verified against what was actually retrieved.
- **No text retrieved**: skip the Claude call entirely; respond with "no relevant text found" and still return any media results.
- **Media to Claude**: not sent (FR-022); only text chunks go to Claude, avoiding image-token cost.
- **Impact**: Claude outage degrades to excerpts + media (spec edge case).

## 5. File validation

- **PDF page count**: [Convention] parse the PDF with a PDF library (e.g. `pypdf`), run after the byte-size check; reject encrypted, corrupt, or >50 pages; reject when extracted text is empty (no OCR; note Gemini itself would OCR native PDFs, but the product embeds extracted text).
- **Audio/video duration**: [Convention] read container metadata with a media-inspection library (e.g. `mutagen` for MP3/WAV; `ffprobe` or PyAV for MP4); require a successful parse and reject files whose reported duration is missing. Total check is done server-side before any embedding call. Third-party choices must be confirmed in the plan; ffprobe adds a system binary dependency to the deployment.
- **MIME/content**: [Convention] sniff magic bytes (e.g. `filetype`/`python-magic` or the parsing libraries above), require extension, sniffed type and a whitelist to agree; TXT must decode as UTF-8 (fallback rejected with a clear message); size is enforced while streaming, not after buffering unbounded content.
- **Failure inventory**: corrupt/truncated media, unsupported codec, encrypted PDF, empty text, decoding errors, duration or page metadata missing, provider silent truncation, provider rate limit/timeouts, S3 write failure after embedding success (or vice versa), Mongo insert failure mid-chunks, duplicate submits.
- **Decision on ordering**: validate (cheap) -> upload to S3 -> embed -> write chunks -> mark file ready. Failure at any step marks the file failed and excludes it from search.

## 6. Security

- **Env handling [Convention]**: all secrets via environment variables loaded by a typed settings object; backend only; `.env` in `.gitignore`, `.env.example` committed; frontend gets only `VITE_API_BASE_URL`.
- **Secrets in Git/logs**: add secret-scanning (pre-commit hook and a CI scan of history), logging filter redacting keys/URIs; `git init` is not yet done in this folder, so the first commit must come after `.gitignore` exists.
- **Validation independence**: backend validates everything; frontend is advisory. The frontend limits come from a shared constants definition mirrored in the API contract so they cannot drift.
- **Public-by-design caveat**: stored files are public to anyone with the URL; the UI must not imply privacy (FR-031).

## Summary of open items carried to planning

1. WebP acceptance by the embedding API (conflict).
2. Video frame cap, 32 vs 120 (conflict, no effect at 30 s).
3. Whether text queries (prefixed) match media vectors (unprefixed) well enough; threshold values per modality.
4. MongoDB cosine score formula.
5. Exact S3 public URL format and lifecycle rule support.
6. `google-genai` pinned version; Claude Haiku 5.5 request parameters.
7. Third-party libraries for PDF, audio and video inspection.

## Plan-phase additions (2026-12-03)

- **google-genai**: PyPI main page shows 3.6.1 (uploaded 2026-11-18) as the current release; some cached pages showed older numbers. Re-check and pin in the lockfile at implementation. Import path and `embed_content` call are documented (section 1.1).
- **Claude Haiku 5.5 request parameters [Doc]**: adaptive thinking is the only mode and is on by default; effort is set through `output_config` (low to max; default medium); `thinking: disabled` is accepted only at effort high or lower; `budget_tokens` is not accepted; omit `temperature`, `top_p`, `top_k`; thinking tokens count against `max_tokens`. Exact model ID `claude-haiku-5-5` confirmed on the overview page. The `anthropic` SDK minimum version supporting `output_config` is **[Unverified]** and must be checked in the SDK changelog.
- **S3 lifecycle [Doc]**: Expiration with `Days` rounds to the next midnight UTC after creation + days; filter by `Prefix`; applies to existing objects too; configured by whoever controls the bucket, with no permissions needed by the application's credentials.
- **S3 public read [Doc]**: granted by a bucket policy (`s3:GetObject` on the prefix) with Block Public Access relaxed; new buckets default to ACLs disabled (Bucket owner enforced).
- Decisions D-01 to D-13 with alternatives are in [plan.md](plan.md#technical-decisions-and-trade-offs).

## Threshold calibration (live, 2026-12-03)

`backend/scripts/calibrate_thresholds.py`, score = (1 + cosine) / 2 computed locally from Gemini vectors.

- Text query to related text: 0.850 – 0.881 (n=6). Text query to unrelated text: 0.740 – 0.783 (n=12).
- Suggested text threshold 0.817, so the default `SIMILARITY_THRESHOLD_TEXT` is now 0.82 (was a guess of 0.60, which would have admitted every unrelated result).
- Scores cluster in a narrow high band, so thresholds must be calibrated per modality, not assumed.
- NOT yet measured: text-to-image/audio/video scores (no real media was available). Image/audio/video defaults (0.55) are uncalibrated placeholders; run the script with `--media-dir` containing `cat*` and `other*` files.

### Media calibration (live, 2026-12-03, `sample-media/`)

- Text query ("Show me cats", "pictures of kittens") to cat images: 0.778 – 0.811 (n=4). To unrelated images (mug, dog): 0.750 – 0.779 (n=4).
- The groups touch (0.778 vs 0.779), so no threshold separates them perfectly. `SIMILARITY_THRESHOLD_IMAGE` set to 0.78: keeps both cat images for "Show me cats" (0.793, 0.811), drops all four unrelated scores, but would drop cat01 for "pictures of kittens" (0.778). Small sample; recheck with more real images.
- Text query to the cat slideshow video: 0.826 – 0.832. No unrelated video exists, so `SIMILARITY_THRESHOLD_VIDEO` (0.55) is still an uncalibrated placeholder.
- Audio: only a synthetic tone exists (not semantic), so `SIMILARITY_THRESHOLD_AUDIO` (0.55) is uncalibrated.
- Text-to-image and text-to-video pairing does work: cat media scored above unrelated media, but with a narrow margin.

### Media calibration, second run (live, 2026-12-03, expanded `sample-media/`)

Ogg/WebM sources were converted to WAV/MP4 in a scratch folder first (the app accepts only mp3/wav/mp4). Queries: "Show me cats", "pictures of kittens". Score = (1 + cosine) / 2.

| Modality | Related scores | Unrelated scores | Threshold set |
|---|---|---|---|
| text | 0.850 – 0.881 (n=6) | 0.740 – 0.783 (n=12) | 0.82 |
| image | 0.739 – 0.811 (n=14, real photos + 2 generated) | 0.726 – 0.779 (n=12, bird, rabbit, mug, dog) | 0.76 |
| audio | 0.763 – 0.792 (n=4, meow + purr) | 0.744 – 0.754 (n=4, rain) | 0.76 |
| video | 0.826 – 0.832 (n=2, slideshow) | 0.752 – 0.755 (n=2, road) | 0.79 |

- Text separates cleanly. Image does NOT: real cat photos and unrelated images overlap, so no absolute threshold is perfect. At 0.76, every cat photo scored for "Show me cats" passes (0.761 – 0.811) and the bird, rabbit and mug images are rejected, but the dog image (0.779) still passes. The earlier 0.78 would have rejected 5 of 7 real cat photos.
- "pictures of kittens" scores real cat photos lower (0.739 – 0.801), so some will fall below 0.76. Ranking by score is more reliable than the cut-off for images.
- Audio and video are separable but sample sizes are tiny (video n=2, audio n=4); one cat video is a slideshow and one audio is a duplicate rain file. Treat these as provisional.
- Text-to-image, text-to-audio and text-to-video pairing works (cat media scores above unrelated media).

### Audio recalibration with real mp3 files (live, 2026-12-03)

Cat audio: meow (8 s) and purr (41 s). Unrelated: rain and thunder (59 s). Same two queries.
- Related audio 0.763 – 0.787 (n=4), unrelated 0.749 – 0.760 (n=2). The rain clip scored exactly 0.760 for "Show me cats", so the earlier 0.76 was on the edge.
- `SIMILARITY_THRESHOLD_AUDIO` set to 0.765: drops the rain clip, keeps the meow (0.787, 0.778) and the purr for "Show me cats" (0.774), but the purr scores 0.763 for "pictures of kittens" and is dropped. Still a small sample (one unrelated audio file).
- Audio up to 59 s embedded without error, so the 60 s limit is accepted by Gemini for these files. Whether long audio is silently truncated is not yet checked (T048).

### File-based search (live, 2026-12-03, T062)

Query: `Cat_Picture.jpg` (real cat photo, not indexed). Indexed: 4 cat images, 3 non-cat images (mug, bird, rabbit), the cat slideshow video, a cat meow and a rain mp3. Ranked results that cleared their thresholds:

| Score | Type | File |
|---|---|---|
| 0.807 | image | cat01.jpg |
| 0.804 | video | cat01_visual_test.mp4 |
| 0.795 | image | Kitten_-_Tabby_1.jpg |
| 0.794 | image | cat02.jpg |
| 0.767 | image | Cat_Photo.jpg |

- A similar cat image ranks first (acceptance 6 met). Bird, rabbit and mug images and both audio clips scored below their thresholds and were not returned.
- Cross-modal image-to-video works (the cat slideshow ranked second, above two cat images). Image-to-audio did not clear the 0.765 threshold for the meow.
- Cat_Photo.jpg only just cleared the image threshold (0.767 vs 0.76), a reminder the threshold sits close to real cat scores.
- Nothing was added to the library by the query (count unchanged).
