# Multimodal RAG App

Upload **text, PDF, images, audio and video**, then search them in plain language ("Show me cats") or attach a file to find similar content. Answers are written by Claude from retrieved text only, with source filenames. Images, audio and video come back as playable results, separately from the answer.

- **Frontend**: React + Vite + TypeScript
- **Backend**: Python + FastAPI
- **Embeddings**: Gemini Embedding 2 (`gemini-embedding-2`, 768 dimensions, one shared vector space for all five types)
- **Vector search**: MongoDB Atlas Vector Search (cosine)
- **File storage**: AWS S3 (originals, public URLs)
- **Answers**: Anthropic Claude Haiku 5.5 (answer text only, never embeddings)

```mermaid
flowchart LR
  U[Browser] --> FE[React app]
  FE -- JSON / multipart --> BE[FastAPI]
  BE --> GEM[Gemini Embedding 2]
  BE --> ATLAS[(MongoDB Atlas<br/>files + chunks + vector index)]
  BE --> S3[(S3 bucket)]
  BE --> CLA[Claude Haiku 5.5]
  U -. public media GET .-> S3
```

Design documents (constitution, spec, plan, data model, OpenAPI contract, tasks) are in [`specs/001-multimodal-rag-app/`](specs/001-multimodal-rag-app/).

## How it works

1. **Upload**: the browser checks type, size, per-type count, audio/video duration and PDF page count, then sends the file. The server repeats every check, stores the original in S3, creates embeddings and saves them in MongoDB. A file is searchable only when its status is `ready`.
2. **Chunking**: TXT and PDF text is split into about 500-word chunks with 50 words of overlap, one vector per chunk. Images, audio and video get one vector each, created directly from the media.
3. **Search**: the query is embedded, MongoDB returns the nearest chunks, a per-type similarity threshold removes weak matches, and chunks are grouped so each file appears once.
4. **Answer**: only retrieved text chunks go to Claude, which must cite filenames. If no text is retrieved, Claude is not called. If Claude fails, search results are still returned.
5. **Attach a file** in the chat to search by example (cross-modal where the model allows it). The attachment is never stored.

## Supported files and limits

| Type | Extensions | Max size | Other limits |
|---|---|---|---|
| Text | `.txt` | 1 MB | |
| PDF | `.pdf` | 10 MB | 50 pages |
| Image | `.png` `.jpg` `.webp` | 5 MB | |
| Audio | `.mp3` `.wav` | 10 MB | 60 seconds |
| Video | `.mp4` (H.264, H.265, AV1 or VP9) | 20 MB | 30 seconds |

At most **20 files per type**. Limits are enforced in the browser and again on the server (the server is authoritative). Files expire after **7 days**.

> **Privacy**: uploaded files are publicly readable by link. Do not upload anything private. The app shows this notice permanently.

## Prerequisites

- Python 3.12, Node.js 20+
- A Gemini API key, an Anthropic API key
- A MongoDB Atlas cluster with Vector Search available
- S3 credentials, bucket and key prefix from the bucket owner (see [S3 setup](#s3-bucket-owner-requirements))

## Configuration

Copy [`backend/.env.example`](backend/.env.example) to `backend/.env` and fill it in. `.env` is git-ignored. Only the frontend variable `VITE_API_BASE_URL` ([`frontend/.env.example`](frontend/.env.example)) reaches the browser; secrets never do.

| Variable | Required | Default | Meaning |
|---|---|---|---|
| `GEMINI_API_KEY` | yes | | Embeddings |
| `ANTHROPIC_API_KEY` | yes | | Answers |
| `MONGODB_URI` | yes | | Atlas connection string |
| `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` | yes | | S3 credentials |
| `S3_KEY_PREFIX` | yes | | Key prefix from the bucket owner, ending with `/` (used as given) |
| `S3_BUCKET` | | `alumnx-rag-demo-media` | Bucket |
| `AWS_REGION` | | `ap-south-1` | Region |
| `MONGODB_DB` | | `multimodal_rag` | Database name |
| `CLAUDE_MODEL` | | `claude-haiku-5-5` | Answer model |
| `CORS_ALLOWED_ORIGINS` | | `http://localhost:5173` | Comma-separated frontend origins |
| `TRUST_PROXY_HEADERS` | | `false` | `true` behind a trusted proxy (Render) so rate limits use the real client address |
| `RATE_LIMIT_PER_MINUTE` | | `30` | Per client, for upload, chat and search |
| `TOP_K` | | `8` | Results returned |
| `OVERFETCH` | | `3` | Chunks fetched per result before grouping |
| `RELATIVE_MARGIN_MEDIA` | | `0.025` | Text queries only: an image, audio or video hit must score within this margin of the best hit of its own type (`0` turns it off) |
| `SIMILARITY_THRESHOLD_TEXT` / `_IMAGE` / `_AUDIO` / `_VIDEO` | | `0.82` / `0.76` / `0.765` / `0.79` | Minimum score per type (see [Tuning](#tuning-relevance)) |
| `CROSS_MODAL_ENABLED` | | `true` | `false` limits file-based search to the same type |
| `FILE_TTL_DAYS` | | `7` | Database expiry |

## MongoDB Atlas setup

1. Create a database user and allow your IP (or the host's) in Network Access.
2. Create the collections' indexes and the vector index from `backend/`:
   ```bash
   python scripts/ensure_indexes.py --vector
   ```
   This creates the TTL and lookup indexes and the `chunks_embedding` vector index (field `embedding`, 768 dimensions, cosine, filter fields `modality` and `expires_at`, definition in [`backend/scripts/vector_index.json`](backend/scripts/vector_index.json)). The vector index takes a minute or two to become queryable.

## S3 bucket owner requirements

The app's credentials can only upload. Public read and 7-day expiry must be configured by whoever controls the bucket. Send them [`docs/s3-bucket-setup.md`](docs/s3-bucket-setup.md). **If the owner does not apply the lifecycle rule, uploaded objects are not deleted from S3** (the database records still expire). Current status is recorded in that document.

## Run locally

```bash
# backend (from backend/)
python -m venv .venv
.venv\Scripts\activate            # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt   # pinned runtime dependencies (what the Docker image uses)
pip install -e ".[dev]"           # adds pytest, ruff, mypy (dependency list lives in pyproject.toml)
uvicorn app.main:create_app --factory --reload --port 8000

# frontend (from frontend/)
npm install
npm run dev                        # http://localhost:5173
```

Health checks: `GET /api/health` (liveness) and `GET /api/health/ready` (database reachable). The OpenAPI contract is in [`specs/001-multimodal-rag-app/contracts/openapi.yaml`](specs/001-multimodal-rag-app/contracts/openapi.yaml); FastAPI also serves `/docs`.

## Tests

```bash
# backend (from backend/): unit + API integration with fake services, no accounts needed
pytest
ruff check . && mypy app
# opt-in live tests against real Gemini, Atlas, S3 and Claude (needs backend/.env)
pytest -m live

# frontend (from frontend/)
npm run lint && npm run typecheck && npm test
npm run e2e                        # Playwright, real FastAPI app with fake services, uses Microsoft Edge
```

Live tests create real records and S3 objects, then delete the database records they created (S3 objects expire through the lifecycle rule). They call Gemini, so a free-tier quota can run out (`429 RESOURCE_EXHAUSTED`).

The Playwright run starts its own servers on ports 5180 and 8010 and needs no accounts. Set `E2E_CHANNEL=chrome` to use Chrome; the bundled Chromium cannot decode H.264 video, which the browser duration check needs.

## Tuning relevance

Gemini scores sit in a narrow band (unrelated content scores about 0.74 to 0.78, related content 0.80 to 0.88), so thresholds must be calibrated, not guessed. `backend/scripts/calibrate_thresholds.py --media-dir <folder>` embeds labelled files (names containing `cat`, `kitten`, `purr` or `meow` count as related, everything else as unrelated) and prints score distributions and a suggested threshold per type. Results and caveats are in [`research.md`](specs/001-multimodal-rag-app/research.md). Image scores for cats and dogs overlap, so a fixed threshold cannot separate them. For text queries `RELATIVE_MARGIN_MEDIA` also drops media that scores well below the best match of its type: on the sample library "Show me cats" now returns `cat02.jpg` and `cat01.jpg` but not the dog photo or `Cat_picture02.jpg`. File queries are not affected, because the best match there can be the very same picture.

### Asking for one file type

If a question names a file type, only that type is searched: "cat images" (also photos, pictures), "cat audio" (sounds, songs), "cat videos" (clips), "cat pdf", "cat txt files", "cat documents" (text and PDF). Several types can be combined ("cat images and videos"). A question that names no type, such as "show me cats", searches every type. The rule is plain keyword matching in `backend/app/services/query_intent.py` (no model call). For `/api/search`, an explicit `modality` in the request overrides it.

## Deployment

[`render.yaml`](render.yaml) describes both services for Render (Blueprint). Order:

1. Atlas: create the cluster and run `ensure_indexes.py --vector` (above).
2. Backend (Docker web service from `backend/Dockerfile`): set the environment variables in the dashboard, with `TRUST_PROXY_HEADERS=true`. Health check path `/api/health`. Verify `GET /api/health/ready`.
3. Frontend (static site): build `npm ci && npm run build`, publish `dist`, set `VITE_API_BASE_URL` to the backend URL.
4. Put the frontend URL into the backend's `CORS_ALLOWED_ORIGINS` and redeploy the backend.
5. Atlas Network Access must allow the backend host (Render has no fixed outbound IPs; a demo may need `0.0.0.0/0` with a strong database password).

Run the container locally: `docker build -t rag-backend backend && docker run --env-file backend/.env -p 8000:8000 rag-backend`. It runs as a non-root user and needs no system packages (PyAV bundles FFmpeg).

## Troubleshooting

| Symptom / code | Cause and fix |
|---|---|
| `429 RESOURCE_EXHAUSTED` in logs, `EMBEDDING_FAILED` (502) | Gemini quota used up; wait or upgrade the plan |
| `DATABASE_FAILED` (503), `/api/health/ready` 503 | Atlas unreachable: check `MONGODB_URI`, network access and cluster state |
| `STORAGE_FAILED` (503) | S3 refused the upload: check keys, bucket, region and that `S3_KEY_PREFIX` is a prefix the keys may write to |
| Search returns nothing right after upload | The vector index is still syncing (seconds to a minute) or the vector index does not exist; run `ensure_indexes.py --vector` |
| Everything unrelated is returned | Thresholds in `.env` are too low; use the values above |
| `RATE_LIMITED` (429) | Too many requests from one address; honour `Retry-After`. Behind a proxy set `TRUST_PROXY_HEADERS=true` |
| `FILE_COUNT_EXCEEDED` (409) | 20 files of that type already stored; wait for expiry |
| Images do not load in results | The bucket has no public-read policy; see the S3 setup document |
| Browser CORS error | Add the frontend origin to `CORS_ALLOWED_ORIGINS` |
| Large uploads fail only when deployed | The host's request timeout or body limit is below 20 MB or about 60 s |

## Security notes

- Secrets live only in `backend/.env` or the host's environment. They are never sent to the browser, never logged (a redaction filter covers messages and tracebacks) and never committed. See [`docs/security-audit.md`](docs/security-audit.md) and [`docs/secret-scan.md`](docs/secret-scan.md).
- Objects are written with `put_object` and a `ContentType`, never an ACL. Keys are `<prefix><random-id>.<ext>`; the filename the user chose is never part of a key.
- Uploaded files are validated by extension, content sniffing and per-type rules, on the server regardless of the browser.
- Upload, chat and search are rate limited per client address (in memory, single process).

## Known limitations

- **S3 expiry depends on the bucket owner.** Database records expire after 7 days on their own; objects only if the owner applies the lifecycle rule.
- **Files are public** by design (assignment requirement).
- **Uploads are processed inside the request** (no background queue). A 20 MB video or a 50-page PDF can take many seconds, and the "Processing" state in the UI is shown after 1.5 s of waiting, not from a real progress signal.
- **One chunk per file reaches Claude.** Search keeps the best chunk of each file, so an answer that needs two separate passages of one long document sees only one.
- **Thresholds are calibrated on small samples** (a handful of images, two real audio clips, one cat video). Audio and video especially need more data.
- **WebP** is converted to PNG for embedding (the original is stored); direct WebP acceptance by Gemini was not relied on.
- **Rate limiting is per process.** Running several instances multiplies the effective limit.
- **Gemini free-tier quotas** can make embedding fail with 502 until they reset.
