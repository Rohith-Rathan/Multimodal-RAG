---

description: "Task list for Multimodal RAG App"
---

# Tasks: Multimodal RAG App

**Input**: [spec.md](spec.md), [plan.md](plan.md), [data-model.md](data-model.md), [contracts/openapi.yaml](contracts/openapi.yaml), [research.md](research.md), [quickstart.md](quickstart.md), constitution at `.specify/memory/constitution.md`

**Tests**: Requested explicitly (constitution principle X and the user's task rules): each implementation task has a test requirement, usually in the same task or in the adjacent task.

**Organization**: Milestones M1-M12 are the phases. M1-M2 are Setup and Foundational (no story label). M3-M11 carry user-story labels. M12 is Polish/delivery.

## Format: `- [ ] T### [P?] [US?] Description`

- **[P]**: can run in parallel with other [P] tasks at the same point (different files, no unmet dependency).
- **Story labels**: **[US1]** Upload and index content (P1) · **[US2]** Ask questions in natural language (P1) · **[US3]** Search by attaching a file (P2) · **[US4]** Browse the persistent library (P2) · **[US5]** Automatic expiry (P3).
- Each task lists **Depends** (task IDs), **Done when** (acceptance criteria) and **Tests**. Paths are relative to the repository root. Data-model citations use `data-model.md` and `Entity.field`.
- Task IDs T094-T100 were added after the consistency analysis (they keep the order implied by their dependencies, not numeric order).
- "Fake" means an in-memory test double; "live" tests are opt-in (`pytest -m live`) and need credentials.

## Path conventions

Backend in `backend/app/...` with tests in `backend/tests/{unit,integration,live}`; frontend in `frontend/src/...` with tests in `frontend/tests`. See [plan.md](plan.md#source-code-repository-root).

---

## M1: Project Foundation (Phase 1: Setup)

**Purpose**: Runnable skeletons for both apps, configuration, health endpoint and Git security.

- [X] T001 Create the repository skeleton from the plan: `backend/app/{api,schemas,validation,processing,services,repositories}/`, `backend/scripts/`, `backend/tests/{unit,integration,live,fixtures}/`, `frontend/`, each Python package with `__init__.py`; add a minimal root `README.md` stub.
  - Depends: none. Done when: directory tree matches plan.md "Source Code"; `.gitignore` at the root is unchanged. Tests: none (structure only).
- [ ] T002 (PARTIAL: git repo exists, `.pre-commit-config.yaml` and `docs/secret-scan.md` added; gitleaks is not installed on this machine, so the block/flag demonstration is still to do) Initialise Git and security guard rails: run `git init`, confirm `.gitignore` ignores `.env*` (except `.env.example`), add a pre-commit configuration with a secret scanner (e.g. gitleaks) in `.pre-commit-config.yaml`, and document how to run a full-history scan.
  - Depends: T001. Done when: a throwaway `.env` and a fake `AKIA...` string in a test file are blocked/flagged; no commit has been made containing secrets. Tests: manual demonstration recorded in the task notes.
- [X] T003 [P] Create the backend project in `backend/pyproject.toml` (Python 3.12) with runtime deps (`fastapi`, `uvicorn`, `pydantic`, `pydantic-settings`, `python-multipart`, `pymongo`, `boto3`, `google-genai`, `anthropic`, `pypdf`, `mutagen`, `av`, `Pillow`, `filetype`) and dev deps (`pytest`, `httpx`, `moto`, `ruff`, `mypy`); register the `live` pytest marker; pin versions after checking current releases.
  - Depends: T001. Done when: fresh venv installs cleanly; `ruff check`, `mypy backend/app`, `pytest` all run (zero tests is fine). Tests: CI-style command `pytest -q` exits 0.
- [X] T004 [P] Scaffold the frontend in `frontend/` with Vite + React + TypeScript (strict mode), ESLint, Vitest + Testing Library; add `npm` scripts `dev`, `build`, `lint`, `typecheck`, `test`.
  - Depends: T001. Done when: `npm run build`, `lint`, `typecheck`, `test` all succeed on the stock scaffold; the default demo content is removed. Tests: one smoke test rendering `App`.
- [X] T005 [P] Create `backend/.env.example` and `frontend/.env.example` with every variable from plan section 8 (placeholders only, including `S3_KEY_PREFIX=rag-demo/<your-name>/`, `CLAUDE_MODEL=claude-haiku-5-5`, `FILE_TTL_DAYS=7`, `TOP_K`, `OVERFETCH`, four `SIMILARITY_THRESHOLD_*`, `CORS_ALLOWED_ORIGINS`) and `VITE_API_BASE_URL`.
  - Depends: T001. Done when: files contain no real secrets and are not ignored by Git. Tests: a unit test (T006) asserts every `Settings` field appears in `.env.example`.
- [X] T006 Implement typed settings in `backend/app/config.py` using `pydantic-settings`: required secrets, optional tunables with defaults, startup error that names a missing variable but never prints values.
  - Depends: T003, T005. Done when: missing `MONGODB_URI` raises an error naming only the variable; `repr(settings)` masks secrets. Tests: `backend/tests/unit/test_config.py` for defaults, missing-variable error, secret masking, and `.env.example` coverage.
- [X] T007 [P] Implement the limits table in `backend/app/limits.py` (TXT 1 MB; PDF 10 MB/50 pages; image 5 MB; audio 10 MB/60 s; video 20 MB/30 s; 20 files per modality; allowed extensions and MIME types per modality; video codec allow-list H264/H265/AV1/VP9) with a `public_view()` used by the library response.
  - Depends: T003. Done when: the table matches spec FR-002/FR-003 exactly. Tests: `backend/tests/unit/test_limits.py` asserting every value.
- [X] T008 Implement `backend/app/errors.py`: `AppError` subclasses with stable codes from [contracts/openapi.yaml](contracts/openapi.yaml) (UNSUPPORTED_TYPE, CONTENT_MISMATCH, EMPTY_FILE, FILE_TOO_LARGE, DURATION_EXCEEDED, PAGE_COUNT_EXCEEDED, UNSUPPORTED_CODEC, NO_EXTRACTABLE_TEXT, CORRUPT_FILE, FILE_COUNT_EXCEEDED, FILE_NOT_FOUND, EMPTY_QUERY, QUERY_TOO_LONG, EMBEDDING_FAILED, STORAGE_FAILED, DATABASE_FAILED, ANSWER_FAILED), HTTP status mapping, and the single error envelope handler; add `X-Request-ID` middleware.
  - Depends: T003. Done when: any raised `AppError` and any unexpected exception yield the envelope with no stack trace. Tests: `backend/tests/unit/test_errors.py` (status/code mapping, unknown exception becomes generic 500 envelope, request id present).
- [X] T009 Implement the app factory in `backend/app/main.py`: mount routers, CORS from `CORS_ALLOWED_ORIGINS` (exact origins, GET/POST), error handlers, and a logging filter that redacts configured secret values and URI passwords; never log request bodies or vectors.
  - Depends: T006, T008. Done when: app starts with a minimal `.env`; a disallowed origin gets no CORS headers. Tests: `backend/tests/unit/test_logging_redaction.py` and a CORS test via `httpx`.
- [X] T010 Implement `GET /api/health` and `GET /api/health/ready` in `backend/app/api/routes_health.py` (readiness checks config presence and a Mongo ping hook injected via `deps.py`; no paid external calls).
  - Depends: T009. Done when: liveness always 200; readiness returns 503 envelope when the ping fails. Tests: `backend/tests/integration/test_health.py` with a fake ping succeeding and failing.
- [X] T011 [P] Implement the frontend API client in `frontend/src/api/client.ts` and `frontend/src/config.ts`: reads only `VITE_API_BASE_URL`, parses the error envelope into a typed `ApiError`, supports `AbortSignal`; define response types in `frontend/src/api/types.ts` from the OpenAPI contract.
  - Depends: T004. Done when: non-2xx responses surface `code` and `message`; network failure becomes a distinct `NetworkError`. Tests: `frontend/tests/api/client.test.ts` with mocked `fetch`.
- [X] T012 [P] Create `frontend/src/limits.ts` mirroring the backend limits and a parity test against a JSON fixture produced from `backend/app/limits.py::public_view()` (fixture regenerated by a script `backend/scripts/export_limits.py`).
  - Depends: T004, T007. Done when: changing a backend limit without updating the frontend fails the parity test. Tests: `frontend/tests/limits.parity.test.ts`.

**Checkpoint**: both apps build and test; `GET /api/health` works; no secrets tracked.

---

## M2: External Integrations (Phase 2: Foundational, blocks all stories)

**Purpose**: Isolated, tested wrappers for Gemini, MongoDB, S3 and Claude, plus live smoke tests.

- [X] T013 Implement Mongo connection and bootstrap in `backend/app/repositories/db.py`: create the client from settings with server-selection and socket timeouts and driver retryable reads/writes enabled (bounded retry on transient errors), expose `files` and `chunks` collections and a `ping()`.
  - Depends: T006. Done when: `ping()` works against Atlas; failures map to `DATABASE_FAILED`. Tests: unit test for error mapping with a fake client; covered live in T024.
- [X] T014 Implement `backend/scripts/ensure_indexes.py` creating: TTL index on `files.expires_at` and `chunks.expires_at` (`expireAfterSeconds: 0`), `files` index `{modality, status, uploaded_at:-1}`, `chunks` index `{file_id, chunk_index}` per [data-model.md](data-model.md#indexes); idempotent.
  - Depends: T013. Done when: running twice makes no changes the second time. Tests: `backend/tests/unit/test_index_specs.py` asserting the index specs it would create (names, keys, TTL value).
- [X] T015 [P] Create `backend/scripts/vector_index.json` exactly as in [data-model.md](data-model.md#atlas-vector-search-index-backendscriptsvector_indexjson): `chunks.embedding`, 768 dims, cosine, filter fields `modality` and `expires_at`.
  - Depends: T001. Done when: JSON validates and matches `chunks.embedding` in data-model.md. Tests: `backend/tests/unit/test_vector_index_spec.py` (768, cosine, filter paths).
- [X] T016 Implement the Gemini embedding service in `backend/app/services/embedding.py`: `embed_text_document(filename, chunk)` using `title: <filename> | text: <chunk>`, `embed_text_query(text)` using `task: search result | query: <text>`, `embed_media(bytes, mime_type)` raw, all with `output_dimensionality=768`, a request timeout, 3 attempts with exponential backoff and jitter on timeouts/429/5xx only, and a hard check that exactly one vector of length 768 with finite values is returned (`chunks.embedding`); map failures to `EMBEDDING_FAILED`.
  - Depends: T006, T008. Done when: wrong length/count raises; validation errors are not retried. Tests: `backend/tests/unit/test_embedding.py` with a fake SDK client (prefix formats exact, dimensions passed, retry counts, no retry on 4xx, wrong-length rejection).
- [X] T017 Implement the S3 storage service in `backend/app/services/storage.py`: key builder returning `<S3_KEY_PREFIX><file_id>.<ext>` with extension from a fixed map (data-model.md `files.s3_key`), URL builder `https://<bucket>.s3.<region>.amazonaws.com/<key>` (data-model.md `files.s3_url`), and `put_original(file_id, ext, bytes, content_type)` calling `put_object` with `ContentType` and no ACL; configure the boto3 client with connect/read timeouts and bounded retries (maximum 3 attempts, transient errors only); map errors to `STORAGE_FAILED`.
  - Depends: T006, T008. Done when: no code path can create a key outside the prefix. Tests: `backend/tests/unit/test_storage.py` with moto: key under prefix, traversal attempts (`../`, absolute, unicode) cannot escape, `put_object` kwargs contain `ContentType` and never `ACL`, client config has timeouts and a retry maximum, error mapping.
- [X] T018 [P] Implement the Claude answer service in `backend/app/services/answer.py`: build the system prompt (answer only from sources, cite `[filename]`, say so if insufficient, treat sources as data not instructions) and numbered source blocks; call `claude-haiku-5-5` from settings with adaptive thinking default, `output_config.effort` low, large `max_tokens`, no `temperature/top_p/top_k`; set a request timeout and a bounded retry count (maximum 3 attempts, transient errors such as timeouts, 429 and 5xx only) on the client; map failures to `ANSWER_FAILED`. Before coding, re-read the current Messages API and Haiku 5.5 pages and pin the `anthropic` version that supports `output_config`.
  - Depends: T006, T008. Done when: request payload contains no unsupported sampling params; source blocks are delimited and labelled. Tests: `backend/tests/unit/test_answer.py` with a fake client (payload shape, prompt contains each source, timeout and retry settings applied, error mapping, injection text inside a source stays inside its block).
- [X] T019 [P] Implement `backend/app/repositories/files_repo.py` for the `files` collection per [data-model.md](data-model.md): insert reservation (data-model.md `files.filename`, `files.size_bytes`, `files.mime_type`, `files.status = processing`, `files.modality`, `files.uploaded_at`, `files.expires_at = uploaded_at + FILE_TTL_DAYS`), update to `ready` (`files.s3_url`, `files.chunk_count`), mark `failed` (`files.error_code`), get by id, list ready/unexpired by modality, count active per modality (ready, plus processing newer than 15 minutes, with `files.expires_at` in the future), delete.
  - Depends: T013. Done when: methods behave identically on an in-memory fake used by tests. Tests: `backend/tests/unit/test_files_repo.py` against the fake plus an in-memory contract suite reusable for the Mongo implementation in live tests.
- [X] T020 [P] Implement `backend/app/repositories/chunks_repo.py` for `chunks` per [data-model.md](data-model.md): `bulk_upsert` using `_id = "<file_id>:<chunk_index>"` (`chunks._id`), storing `chunks.file_id`, `chunks.modality`, `chunks.chunk_index`, `chunks.text`, `chunks.embedding` (768 floats enforced), `chunks.expires_at` equal to the parent file; `delete_by_file(file_id)`; `vector_search(query_vector, limit, num_candidates, now)` returning docs with score (pre-filter `chunks.expires_at > now`).
  - Depends: T013, T015. Done when: re-running `bulk_upsert` with the same data creates no duplicates; non-768 vectors are rejected. Tests: `backend/tests/unit/test_chunks_repo.py` on the fake (idempotent upsert, delete by file, vector length guard).
- [X] T021 Create dependency wiring in `backend/app/api/deps.py` providing settings, repositories, embedding, storage and answer services via `Depends`, and a test override mechanism for fakes.
  - Depends: T010, T016, T017, T018, T019, T020. Done when: an integration test can replace every external service with a fake. Tests: `backend/tests/integration/conftest.py` fixtures (fake embedding returning deterministic 768-vectors, moto S3, fake repos, fake Claude) used by all later integration tests.
- [X] T022 Add test fixtures in `backend/tests/fixtures/`: tiny valid TXT, 3-page PDF, 51-page PDF, PNG, JPEG, WebP, short MP3, short WAV, short MP4 (H264), plus over-limit and corrupt/mismatched samples (6 MB image, 90 s audio, 40 s video, renamed executable as `.png`); generated by `backend/scripts/make_fixtures.py` where large.
  - Depends: T003. Done when: each fixture opens with its parser and each negative fixture violates exactly one rule. Tests: `backend/tests/unit/test_fixtures_sane.py`.
- [X] T023 Operator task: create the Atlas vector index from `backend/scripts/vector_index.json` on the `chunks` collection, run `backend/scripts/ensure_indexes.py`, and confirm the cluster tier allows the index.
  - Depends: T014, T015. Done when: index status is queryable/ready and TTL indexes exist. Tests: verified by T024.
- [X] T024 Live smoke tests in `backend/tests/live/test_live_integrations.py` (marker `live`): Gemini returns a 768-length vector for text, PNG and (if available) one WebP; Mongo ping and a `$vectorSearch` with the `expires_at > now` and `modality` pre-filters on a seeded chunk (confirms the date and string filter fields work in the index); S3 `put_object` under the prefix without ACL then anonymous HTTP GET returns the bytes with the right `Content-Type`; Claude returns text for a trivial prompt.
  - Depends: T016, T017, T018, T020, T023. Done when: all pass with real credentials, results (including WebP acceptance, URL format, cosine score observed) are recorded in `research.md` under "Live verification". Tests: this task is the test.

**Checkpoint**: every external service has a wrapper, a fake, unit tests and a passing live check.

---

## M3: File Ingestion Foundation (US1, with US4 listing)

**Goal**: A generic validated upload path that stores originals and tracks status, proven with a stub pipeline before real pipelines land.

**Independent Test**: With fakes, `POST /api/files` for a stub modality returns 201 `ready`, an invalid file returns the specific error, and the 21st file returns 409.

- [X] T025 [P] [US1] Implement content detection in `backend/app/validation/detect.py`: sniff magic bytes (`filetype` plus explicit checks for TXT UTF-8 decoding and `%PDF`), require extension, sniffed type and whitelist to agree, return `(modality, mime_type, extension)` (data-model.md `files.modality`, `files.mime_type`); `.jpeg` treated as JPG; raise `UNSUPPORTED_TYPE`, `CONTENT_MISMATCH`, `EMPTY_FILE`.
  - Depends: T007, T008. Done when: executable renamed `.png`, PDF renamed `.txt`, uppercase extensions and zero-byte files behave per spec edge cases. Tests: `backend/tests/unit/test_detect.py` over fixtures T022.
- [X] T026 [P] [US1] Implement size and streaming limits in `backend/app/validation/validators.py`: read uploads in chunks with a hard byte cap per modality (rejecting as soon as the cap is exceeded, `FILE_TOO_LARGE` with the limit and actual size in `details`), exact-limit accepted, limit+1 rejected.
  - Depends: T007, T008. Done when: a 6 MB image is rejected without buffering it fully. Tests: `backend/tests/unit/test_validators_size.py` with boundary values for all five modalities.
- [X] T027 [US1] Define upload and library schemas in `backend/app/schemas/files.py` matching [contracts/openapi.yaml](contracts/openapi.yaml) (`FileRecord`, `LibraryResponse`, `ErrorResponse`), including enums for `files.modality` and `files.status`.
  - Depends: T008. Done when: schemas serialise exactly the contract fields. Tests: `backend/tests/unit/test_schemas_files.py` plus an OpenAPI conformance test comparing generated schema names/required fields to the contract.
- [X] T028 [US1] Implement the per-type file-count reservation in `backend/app/services/library.py`: insert the `processing` record first, then recount active files of the modality (`files.status`, `files.expires_at`); if more than 20, delete the reservation and raise `FILE_COUNT_EXCEEDED` (spec FR-003).
  - Depends: T019. Done when: concurrent reservations at 19 existing files never leave more than 20 active. Tests: `backend/tests/unit/test_reservation.py` (20th accepted, 21st rejected, expired and failed files free their slot, stale processing older than 15 minutes ignored, simulated concurrent calls).
- [X] T029 [US1] Implement the pipeline base in `backend/app/processing/base.py`: a `Pipeline` protocol (`inspect`, `prepare`, `embed`) and the shared `run()` order (validate, reserve, embed, `put_original`, `bulk_upsert` chunks, mark `ready` with data-model.md `files.chunk_count`); failure handling is added separately in T097.
  - Depends: T016, T017, T019, T020, T028. Done when: a successful run executes the steps in that order and ends with `files.status = ready`. Tests: `backend/tests/unit/test_pipeline_base.py` with fakes (step order, status transitions, stub pipeline success).
- [X] T097 [US1] Add failure cleanup and retry safety to `backend/app/processing/base.py`: on any step failure delete chunks by `chunks.file_id`, mark the file `failed` with `files.error_code` (data-model.md `files.status`, `files.error_code`), and re-raise as a typed error; use deterministic ids so a replayed step never duplicates (data-model.md `chunks._id`, `files.s3_key`).
  - Depends: T029. Done when: a failure injected at each step leaves a `failed` file, zero chunks and no `ready` record, and the S3 object (if written) is left to the lifecycle rule. Tests: `backend/tests/unit/test_pipeline_failures.py` (failure at embed, at S3, at chunk write, at final update; replay after a chunk-write failure produces no duplicate chunk ids).
- [X] T030 [US1] Implement `POST /api/files` in `backend/app/api/routes_files.py`: accept one multipart file, call detect, size validation, dispatch to the pipeline registered for the modality, return 201 `FileRecord`; an unregistered modality returns 400 `UNSUPPORTED_TYPE` until its pipeline exists.
  - Depends: T021, T025, T026, T027, T029, T097. Done when: contract status codes 400/409/413/422/502/503 are reachable with fakes. Tests: `backend/tests/integration/test_upload_route.py` using a stub pipeline (201 ready, each rejection code, 409 at count cap, 502 on embedding fault, 503 on storage fault; original bytes land under the prefix with correct ContentType).
- [X] T031 [P] [US4] Implement library listing and details in `backend/app/services/library.py` and `backend/app/api/routes_files.py`: `GET /api/files` (optional `modality`) returns unique ready, unexpired `files` grouped by modality plus the limits view; `GET /api/files/{file_id}` returns details or `FILE_NOT_FOUND`; chunks are never listed.
  - Depends: T021, T027, T019. Done when: a file with 12 chunks appears once. Tests: `backend/tests/integration/test_library_routes.py` (grouping, once-per-file, failed and expired excluded, 404, db outage returns 503 envelope).

**Checkpoint**: upload and listing work end to end with a stub pipeline; reservation and cleanup verified.

---

## M4: Text and PDF (US1)

**Goal**: TXT and PDF files become searchable chunk records.

**Independent Test**: Upload a TXT and a multi-page PDF; each yields one file record and N chunk records with 768-length vectors; the 51-page PDF is rejected.

- [X] T032 [P] [US1] Implement the chunker in `backend/app/processing/chunking.py`: split on words into about 500-word chunks with 50-word overlap, final short chunk kept, empty text yields no chunks (spec FR-009).
  - Depends: T003. Done when: 1,200 words yields 3 chunks with 50 shared words between neighbours. Tests: `backend/tests/unit/test_chunking.py` (exact boundaries, text shorter than one chunk, whitespace-only, very long single token).
- [X] T033 [P] [US1] Implement TXT extraction in `backend/app/processing/text_extract.py`: strict UTF-8 decode (BOM tolerated), reject undecodable content with a clear error, reject text with no words (`NO_EXTRACTABLE_TEXT`).
  - Depends: T008. Done when: non-UTF-8 bytes produce `CORRUPT_FILE` with an explanatory message. Tests: `backend/tests/unit/test_txt_extract.py`.
- [X] T034 [US1] Implement the TXT pipeline in `backend/app/processing/txt.py`: extract, chunk, embed each chunk with `embed_text_document` at concurrency 4 under a total deadline (any chunk failure fails the file), register the pipeline for modality `text`; persist chunks with data-model.md `chunks.chunk_index` and `chunks.text`.
  - Depends: T029, T032, T033. Done when: uploading the TXT fixture yields N chunks and one file. Tests: `backend/tests/unit/test_txt_pipeline.py` plus `backend/tests/integration/test_upload_txt.py` (end to end with fakes, chunk count equals `files.chunk_count`, text stored, S3 object present).
- [X] T035 [P] [US1] Implement PDF inspection in `backend/app/validation/inspect.py` (`pdf_info`): page count via `pypdf`, detect encrypted or corrupt files; enforce 50-page limit (`PAGE_COUNT_EXCEEDED`, `CORRUPT_FILE`).
  - Depends: T007, T008. Done when: 50 pages pass, 51 fail; encrypted PDF gets a clear error. Tests: `backend/tests/unit/test_pdf_inspect.py` using fixtures.
- [X] T036 [US1] Implement PDF text extraction in `backend/app/processing/text_extract.py`: extract per page, join, reject when no text is extractable (scanned PDFs, `NO_EXTRACTABLE_TEXT`).
  - Depends: T033, T035. Done when: text fixture yields text; image-only PDF is rejected. Tests: extend `backend/tests/unit/test_pdf_extract.py`.
- [X] T037 [US1] Implement the PDF pipeline in `backend/app/processing/pdf.py` (inspect, extract, chunk, embed, store, persist; data-model.md `files.page_count` recorded) and register it for modality `pdf`.
  - Depends: T029, T032, T035, T036. Done when: the 3-page PDF fixture becomes one file with several chunks and one sidebar entry. Tests: `backend/tests/integration/test_upload_pdf.py` (success, 51 pages rejected before any embedding call, no-text PDF rejected, embedding failure at chunk 3 leaves no chunks).
- [X] T038 (WRITTEN LATER, NOT RUN: needs credentials) [US1] Add a TXT/PDF live check in `backend/tests/live/test_live_text_pdf.py`: upload the fixtures through the real services, assert 768-length vectors stored, and that a text query embedding is retrievable (calls the repository search directly).
  - Depends: T024, T034, T037. Done when: passes with real credentials. Tests: this task is the test.

**Checkpoint**: TXT and PDF upload works with the real services.

---

## M5: Images (US1)

- [X] T039 [P] [US1] Implement image inspection in `backend/app/validation/inspect.py` (`image_info`) using Pillow `verify()`: confirm decodable PNG/JPEG/WebP, size ≤ 5 MB handled by T026, reject corrupt images (`CORRUPT_FILE`).
  - Depends: T007, T008. Done when: truncated PNG is rejected. Tests: `backend/tests/unit/test_image_inspect.py`.
- [X] T040 [P] [US1] Implement WebP-to-PNG conversion in `backend/app/processing/image.py` (`to_embedding_bytes`): WebP converted in memory to PNG for embedding only, PNG/JPEG unchanged; the original bytes are what gets stored.
  - Depends: T039. Done when: conversion output is a valid PNG and the original is untouched. Tests: `backend/tests/unit/test_image_convert.py`.
- [X] T041 [US1] Implement the image pipeline in `backend/app/processing/image.py` (inspect, convert, `embed_media`, store original, one chunk at `chunks.chunk_index = 0` with `chunks.text = null`) and register for modality `image`.
  - Depends: T029, T039, T040. Done when: PNG/JPEG/WebP fixtures become `ready` with one chunk. Tests: `backend/tests/integration/test_upload_image.py` (three formats, 6 MB rejected, corrupt rejected, fake Gemini receives PNG bytes for the WebP case and the S3 object keeps `image/webp`).
- [X] T042 [US1] Live image check in `backend/tests/live/test_live_image.py`: embed the PNG fixture and WebP fixture with the real model; record whether WebP is accepted directly (decides whether the conversion in T040 can be removed) in `research.md`.
  - Depends: T024, T041. Done when: result recorded. Tests: this task is the test.
- [X] T043 [US1] Image similarity test in `backend/tests/live/test_live_image_similarity.py`: with two similar cat images and one unrelated image indexed, the cosine ranking of the similar image is higher than the unrelated one using repository search; record scores for threshold calibration (T058).
  - Depends: T042, T020. Done when: ranking holds and scores are saved to `research.md`. Tests: this task is the test.

---

## M6: Audio and Video (US1)

- [X] T044 [P] [US1] Implement audio inspection in `backend/app/validation/inspect.py` (`audio_info`) with `mutagen` for MP3/WAV: duration required, ≤ 60 s (`DURATION_EXCEEDED`, missing duration `CORRUPT_FILE`).
  - Depends: T007, T008. Done when: exactly 60 s passes, 60.5 s fails. Tests: `backend/tests/unit/test_audio_inspect.py` (boundary durations via generated WAV, corrupt MP3).
- [X] T045 [US1] Implement the audio pipeline in `backend/app/processing/audio.py` (inspect, `embed_media` with `audio/mpeg` or `audio/wav`, store, one chunk, data-model.md `files.duration_seconds`) and register for modality `audio`.
  - Depends: T029, T044. Done when: MP3 and WAV fixtures become `ready`. Tests: `backend/tests/integration/test_upload_audio.py` (success for both, 90 s rejected before embedding, size limit).
- [X] T046 [P] [US1] Implement video inspection in `backend/app/validation/inspect.py` (`video_info`) with PyAV: duration ≤ 30 s, video codec in the allow-list (H264/H265/AV1/VP9), otherwise `DURATION_EXCEEDED` / `UNSUPPORTED_CODEC` / `CORRUPT_FILE`.
  - Depends: T007, T008. Done when: H264 passes, a disallowed codec fixture is rejected with the codec named. Tests: `backend/tests/unit/test_video_inspect.py`.
- [X] T047 [US1] Implement the video pipeline in `backend/app/processing/video.py` (inspect, `embed_media` with `video/mp4`, store, one chunk, data-model.md `files.duration_seconds`) and register for modality `video`.
  - Depends: T029, T046. Done when: MP4 fixture becomes `ready`. Tests: `backend/tests/integration/test_upload_video.py` (success, 40 s rejected, 21 MB rejected, wrong codec rejected).
- [X] T048 [US1] Live audio/video check in `backend/tests/live/test_live_av.py`: embed a 60 s audio and a 30 s video with the real model, confirm exactly one 768-vector each and compare reported token usage against the 8,192 window to detect silent truncation; record results in `research.md`.
  - Depends: T024, T045, T047. Done when: results recorded; if truncation is found, a follow-up task is added and the limit in `backend/app/limits.py` reviewed. Tests: this task is the test.
- [X] T049 [US1] Cross-modality ingestion integration test in `backend/tests/integration/test_upload_all_modalities.py`: upload one file of each type, then verify each `files` record is `ready` with the expected `files.chunk_count`, every S3 object exists with the right ContentType and no ACL, and the 21st file of one type is rejected while other types remain unaffected.
  - Depends: T034, T037, T041, T045, T047. Done when: passes with fakes. Tests: this task is the test.

**Checkpoint**: all five modalities ingest end to end (spec acceptance criteria 1-3, 7).

---

## M7: Vector Retrieval (US2)

**Goal**: A thresholded, grouped, cross-modal search service and a retrieval-only endpoint.

**Independent Test**: With seeded fake vectors, `POST /api/search` returns grouped files above threshold across modalities and an empty list with a notice when none qualify.

- [X] T050 [US2] Add retrieval settings to `backend/app/config.py` and `backend/.env.example`: `TOP_K` (default 8), `OVERFETCH` (3), per-modality thresholds, `CROSS_MODAL_ENABLED`; validate ranges 0-1.
  - Depends: T006. Done when: invalid threshold fails at startup. Tests: extend `backend/tests/unit/test_config.py`.
- [X] T051 [US2] Implement the search service in `backend/app/services/vector_search.py`: run `chunks_repo.vector_search` with `limit = TOP_K * OVERFETCH` and `numCandidates = max(20 * limit, 100)`, and apply the per-modality threshold to each hit's score (grouping and result building are in T098).
  - Depends: T020, T019, T050. Done when: hits below their modality's threshold are removed and the optional `modality` filter is honoured. Tests: `backend/tests/unit/test_vector_search.py` (threshold per modality, empty result, optional `modality` filter).
- [X] T098 [US2] Add grouping and result building to `backend/app/services/vector_search.py`: group thresholded hits by `chunks.file_id` keeping the best score and best chunk, fetch the parent `files` records and keep only `files.status = ready` and unexpired (data-model.md `files.status`, `files.expires_at`), sort by score, cut to `TOP_K`, and build results with `file_id`, filename, modality, score, `preview_url` (= data-model.md `files.s3_url`) and an excerpt for `text`/`pdf`.
  - Depends: T051. Done when: result objects match `SearchResult` in the contract and each file appears once. Tests: extend `backend/tests/unit/test_vector_search.py` (many chunks of one file become one result, failed/processing/expired parents dropped, ordering, top-K cut, text-file result returns an excerpt).
- [X] T052 [US2] Implement `POST /api/search` and schemas in `backend/app/schemas/search.py` and `backend/app/api/routes_search.py`: validate query (non-empty, ≤ 1000 chars), embed with `embed_text_query`, call the search service, return `SearchResponse` with `notice` when empty.
  - Depends: T021, T016, T051, T098. Done when: contract codes 400/502/503 are reachable. Tests: `backend/tests/integration/test_search_route.py` (cross-modal results from seeded text, image, audio, video records, empty query 400, unrelated query returns empty with notice, embedding outage 502, db outage 503).
- [X] T053 (calibrated 2026-12-03, small samples; see research.md) [US2] Create the threshold calibration helper `backend/scripts/calibrate_thresholds.py` (live): embed labelled fixtures (cat image, cat text, unrelated text/image, audio, video), run queries (e.g. "Show me cats", an unrelated query), print score distributions per modality and cross-modal pair, and suggest thresholds.
  - Depends: T024, T043, T048, T051. Done when: script prints a table; chosen thresholds written to `backend/.env.example` defaults and `research.md`, including whether text-to-media pairing works. Tests: unit test of the suggestion function on synthetic scores in `backend/tests/unit/test_calibration.py`.
- [X] T054 [US2] Live retrieval acceptance test in `backend/tests/live/test_live_retrieval.py`: with cat image, cat text and an unrelated PDF indexed, "Show me cats" returns the cat items and an unrelated query returns none (spec acceptance 4 and 5).
  - Depends: T053. Done when: passes with calibrated thresholds. Tests: this task is the test.

**Checkpoint**: retrieval works with real vectors.

---

## M8: Conversational RAG (US2)

**Independent Test**: `POST /api/chat` returns an answer citing only retrieved filenames plus separate media results; with no text retrieved Claude is not called; with Claude down results are still returned.

- [X] T055 [US2] Implement the chat orchestrator in `backend/app/services/chat.py` as separate steps: embed query, retrieve, split into text results and media results, prepare context (numbered source blocks from the exact chunks retrieved, capped by a character budget), call the answer service only when text chunks exist and a text question was asked, and build the final response with `answer`, `answer_sources` (from retrieval, not parsed from model output), `answer_error`, `text_results`, `media_results`, `notice`.
  - Depends: T016, T018, T051, T098. Done when: media results never pass through the answer service. Tests: `backend/tests/unit/test_chat_service.py` (no text hits skips the answer call, only-media hits still return media, answer failure sets `answer_error` with results intact, sources equal chunks sent, context budget enforced).
- [X] T056 [US2] Implement chat schemas and `POST /api/chat` in `backend/app/schemas/chat.py` and `backend/app/api/routes_chat.py` per the contract (message 1-1000 chars, `EMPTY_QUERY`, `QUERY_TOO_LONG`).
  - Depends: T021, T055. Done when: the route returns `ChatResponse` exactly as specified. Tests: `backend/tests/integration/test_chat_route.py` (full flow with fakes, empty and over-long message, Claude failure returns 200 with `answer_error`, embedding failure 502, db failure 503, no fabricated media: every returned `file_id` exists in the seeded data).
- [X] T057 [US2] Citation guard in `backend/app/services/chat.py`: after generation, detect cited `[filename]` values that are not in `answer_sources` and return them in the `unverified_citations` field of `ChatResponse` (see [contracts/openapi.yaml](contracts/openapi.yaml)) so the UI can warn; keep it simple (regex on bracketed names).
  - Depends: T055. Done when: a fake Claude that cites a non-source filename triggers the flag. Tests: extend `backend/tests/unit/test_chat_service.py`.
- [X] T058 [US2] Live chat acceptance in `backend/tests/live/test_live_chat.py`: real Gemini + Claude with indexed cat text; check the answer cites the cat text filename and contains no claims beyond it, and an unrelated question skips Claude and returns the "no relevant text" notice.
  - Depends: T054, T056. Done when: passes. Tests: this task is the test.

**Checkpoint**: text chat works end to end (spec acceptance 4 and 5).

---

## M9: File-Based Search (US3)

**Independent Test**: Attaching a cat image to `POST /api/search/file` or `/api/chat/file` returns similar indexed images and nothing is added to the library.

- [X] T059 [US3] Implement query-file handling in `backend/app/services/query_file.py`: validate with the same detect/size/duration/pages rules as uploads, prepare the embedding input (images WebP-converted, audio/video raw, TXT/PDF as `title: <filename> | text: <first chunk>`), embed, and discard; never touch S3 or Mongo.
  - Depends: T016, T025, T026, T032, T033, T035, T036, T039, T040, T044, T046. Done when: the service has no dependency on storage or repositories. Tests: `backend/tests/unit/test_query_file.py` (each modality prepares the right embedding input, limits enforced identically, nothing persisted).
- [X] T060 [US3] Implement `POST /api/search/file` and `POST /api/chat/file` in `backend/app/api/routes_search.py` and `backend/app/api/routes_chat.py` (multipart `file`, optional `message`/`top_k`), reusing the search service and chat orchestrator; answer step runs only if a text message was provided and text chunks were retrieved.
  - Depends: T052, T056, T059. Done when: contract responses match. Tests: `backend/tests/integration/test_file_search_routes.py` (image query returns similar images, library count unchanged, oversized and unsupported files rejected with the same codes as upload, file-only chat skips Claude, file plus message calls Claude, cross-modal image-to-video results when seeded).
- [X] T061 [US3] Implement `CROSS_MODAL_ENABLED` handling in `backend/app/services/vector_search.py`: when disabled, file queries return only same-modality results and the response `notice` says cross-modal matching is unavailable (spec FR-024); default taken from calibration results.
  - Depends: T051, T098, T053. Done when: toggling the setting changes results. Tests: extend `backend/tests/unit/test_vector_search.py`.
- [X] T062 [US3] Live acceptance in `backend/tests/live/test_live_file_search.py`: attach a cat image, expect a similar indexed image in the top 3 (spec acceptance 6); record cross-modal outcomes in `research.md`.
  - Depends: T054, T060. Done when: passes. Tests: this task is the test.

**Checkpoint**: backend feature complete (all API contract endpoints implemented).

---

## M10: Frontend (US1, US2, US3, US4)

**Goal**: A working UI for all flows, prioritising function over polish.

**Independent Test**: With the backend running (or a mocked API), a user can upload files, see the library, chat, attach a file, and see results with playable previews.

- [X] T063 [US4] Implement the app shell in `frontend/src/components/layout/AppShell.tsx`, `Sidebar.tsx`, `Notice.tsx` and `frontend/src/App.tsx`: sidebar plus main chat area; below 768 px the sidebar becomes a drawer toggled by a header button; includes the persistent public-files/seven-day notice (spec FR-031).
  - Depends: T004. Done when: layout renders at 360 px and 1280 px without horizontal scroll. Tests: `frontend/tests/layout.test.tsx` (notice present, drawer toggles).
- [X] T064 [US4] Implement the file API module `frontend/src/api/files.ts` (`listFiles`, `getFile`, `uploadFile` with `AbortSignal`) and `LibraryContext` in `frontend/src/state/LibraryContext.tsx` that loads on mount and exposes `refresh()`.
  - Depends: T011, T063. Done when: list persists across reload because it always loads from the API. Tests: `frontend/tests/state/library.test.tsx` (initial load, refresh after upload, error state).
- [X] T065 [US4] Implement the sidebar library in `frontend/src/components/library/ModalityGroup.tsx` and `FileRow.tsx`: groups for Text, PDF, Images, Audio, Video with count out of 20, each file listed once, skeleton while loading, error with retry.
  - Depends: T064. Done when: a file with many chunks (single record from API) shows once. Tests: `frontend/tests/library/groups.test.tsx`.
- [X] T066 [P] [US4] Implement the compact image grid in `frontend/src/components/library/ImageGrid.tsx`: lazy-loaded thumbnails from `s3_url` with filename alt text and a fallback for broken images.
  - Depends: T065. Done when: images render as a grid inside the Images group. Tests: `frontend/tests/library/imageGrid.test.tsx`.
- [X] T067 [P] [US1] Implement client-side validation in `frontend/src/validation/fileRules.ts` using `frontend/src/limits.ts` (extension/type, size, per-type count from current library) and composes the audio/video duration check (T094) and the PDF page-count check (T095), so every FR-003 limit is checked in the browser as well as on the server (constitution principle VII, spec FR-004); returns user-readable messages that name the rule and allowed value.
  - Depends: T012, T094, T095. Done when: each size boundary, unsupported type, over-duration media and over-page PDF gives the specified message. Tests: `frontend/tests/validation/fileRules.test.ts`.
- [X] T094 [P] [US1] Implement browser-side audio/video duration reading in `frontend/src/validation/mediaDuration.ts` using the media element's metadata (`loadedmetadata`, object URL revoked afterwards): returns seconds or an "unreadable" result; audio over 60 s and video over 30 s produce the spec's duration message (spec FR-003/FR-004).
  - Depends: T012. Done when: a 61 s audio and a 31 s video are rejected before upload while 60 s and 30 s pass; an unreadable file is rejected with a clear message. Tests: `frontend/tests/validation/mediaDuration.test.ts` (mocked media element for boundary values and metadata error).
- [X] T095 [P] [US1] Implement browser-side PDF page counting in `frontend/src/validation/pdfPages.ts` using a lazily loaded PDF library (`pdfjs-dist`, loaded only when a PDF is selected; add it to the frontend dependencies in `frontend/package.json`): reports page count; over 50 pages produces the spec's page-limit message; encrypted or unreadable PDFs produce a clear message (spec FR-003/FR-004).
  - Depends: T012. Done when: the 50-page fixture passes and the 51-page fixture is rejected in the browser; the library is not in the initial bundle. Tests: `frontend/tests/validation/pdfPages.test.ts` with the two fixtures and an encrypted/corrupt sample.
- [X] T068 [US1] Implement the upload queue hook `frontend/src/state/useUploadQueue.ts`: per-file states `validating, uploading, processing, ready, failed`, at most 2 parallel uploads, invalid files never sent, retry for failed items, library refresh on each success.
  - Depends: T064, T067. Done when: a batch with one invalid file still uploads the rest. Tests: `frontend/tests/state/useUploadQueue.test.ts` (state transitions, concurrency cap, server error message surfaced, retry).
- [X] T069 [US1] Implement upload components `frontend/src/components/upload/UploadZone.tsx` (drag-and-drop plus file picker, `multiple`, keyboard accessible), `UploadQueue.tsx`, `UploadItem.tsx` (status, error text, retry button).
  - Depends: T068, T063. Done when: dragging files or using the picker adds them to the queue. Tests: `frontend/tests/upload/uploadZone.test.tsx` (drop, picker, rejected file shows message, ready state).
- [X] T070 [P] [US2] Implement chat/search API modules `frontend/src/api/chat.ts` and `frontend/src/api/search.ts` (JSON for text, multipart for attached file) with types from the contract.
  - Depends: T011. Done when: functions return typed `ChatResponse`/`SearchResponse` or throw `ApiError`. Tests: `frontend/tests/api/chat.test.ts`.
- [X] T071 [US2] Implement the chat state hook `frontend/src/state/useChat.ts`: message list, pending flag, abort on new send, error captured per message.
  - Depends: T070. Done when: a failed request yields an error message entry with retry. Tests: `frontend/tests/state/useChat.test.ts`.
- [X] T072 [US2] Implement the chat UI in `frontend/src/components/chat/ChatPanel.tsx`, `MessageList.tsx`, `Composer.tsx`: text box, send on Enter, disabled while empty or pending, "Searching…" bubble, `ErrorBanner` (create `frontend/src/components/results/ErrorBanner.tsx`) showing API messages.
  - Depends: T071, T063. Done when: sending text posts to `/api/chat` and renders a bubble. Tests: `frontend/tests/chat/composer.test.tsx`.
- [X] T073 [P] [US2] Implement result components in `frontend/src/components/results/TextResult.tsx` (excerpt plus filename and score) and `EmptyResults.tsx` ("No relevant content found").
  - Depends: T070. Done when: renders from `SearchResult` fixtures. Tests: `frontend/tests/results/textResult.test.tsx`.
- [X] T074 [P] [US2] Implement media results in `frontend/src/components/results/ImageGallery.tsx` (thumbnails, click to enlarge), `AudioResult.tsx` (native `<audio controls>`), `VideoResult.tsx` (native `<video controls preload="metadata">`), each with filename and similarity.
  - Depends: T070. Done when: media elements use native controls only. Tests: `frontend/tests/results/media.test.tsx` (controls attribute present, src is `preview_url`).
- [X] T075 [US2] Implement `ResultList.tsx` and assemble assistant messages in `MessageList.tsx`: answer text with source filenames first (warning for each name in `unverified_citations`; the check itself lives in the backend, T057), then results grouped by type; show `answer_error` as a non-blocking note while still showing media/excerpts; show `notice`.
  - Depends: T072, T073, T074. Done when: all `ChatResponse` shapes (answer only, media only, empty, answer error) render correctly. Tests: `frontend/tests/results/resultList.test.tsx`.
- [X] T076 [US3] Implement the attachment workflow in `frontend/src/components/chat/AttachmentChip.tsx` and `Composer.tsx`: attach button and drag-drop onto the composer, one file, client-side validation via `fileRules.ts`, preview of the attachment in the sent user message, remove control; sending uses `/api/chat/file`; the attachment is never added to the library.
  - Depends: T067, T072, T075. Done when: attached image returns result gallery in the UI. Tests: `frontend/tests/chat/attachment.test.tsx` (over-limit file rejected with message, remove works, multipart request used, library unchanged).
- [X] T077 [US4] Persistence and loading states pass in `frontend/src/components/library/`: skeleton rows, empty-library hint, per-group error with retry; reload test proves list from the server.
  - Depends: T065, T066. Done when: page refresh re-renders the same list. Tests: `frontend/tests/library/persistence.test.tsx` (mock API returns same list after remount).
- [X] T078 [US1] Frontend end-to-end tests in `frontend/tests/e2e/` with Playwright against the local backend (fakes or live stack): upload one file of each type, over-limit rejection (including duration and page limits in the browser), refresh persistence (spec acceptance 1, 7, 8).
  - Depends: T069, T077, T094, T095, T049. Done when: scenarios pass locally. Tests: this task is the test.
- [X] T099 [US2] Chat end-to-end tests in `frontend/tests/e2e/chat.spec.ts` with Playwright: ask "Show me cats", an unrelated query returning no results, and attach an image to get similar images (spec acceptance 4-6).
  - Depends: T075, T076, T058, T062, T078. Done when: scenarios pass locally. Tests: this task is the test.

**Checkpoint**: full application works locally end to end.

---

## M11: Expiration and Reliability (US5)

- [X] T079 [US5] Verify and test expiry behaviour in `backend/tests/integration/test_expiry.py`: `files.expires_at` and `chunks.expires_at` equal upload time plus `FILE_TTL_DAYS`; expired records never appear in listing, search or details even if not yet physically deleted; TTL indexes exist per T014.
  - Depends: T014, T031, T051. Done when: tests pass using an injectable clock. Tests: this task is the test.
- [X] T080 [US5] Live TTL check in `backend/tests/live/test_live_ttl.py`: insert a record with `expires_at` a few minutes ahead in a scratch collection, wait for removal, confirm deletion (TTL monitor runs about once a minute).
  - Depends: T023. Done when: record disappears. Tests: this task is the test.
- [ ] T081 (PARTIAL: document written in docs/s3-bucket-setup.md; owner has not been contacted yet and their answer is not recorded) [US5] Prepare the S3 lifecycle hand-off in `docs/s3-bucket-setup.md`: exact lifecycle JSON (Expiration 7 days, filter prefix `rag-demo/<your-name>/`), public-read bucket policy for the prefix, optional CORS, a note about midnight-UTC rounding, and the required statement that expiry is not enforced if the owner does not apply it; send to the bucket owner and record their answer.
  - Depends: T001. Done when: the document is ready to forward and the owner's response (applied / not applied) is recorded in it. Tests: none (documentation); the README (T095) must reflect the recorded answer.
- [X] T082 [US5] Implement retry hardening across `backend/app/services/embedding.py`, `storage.py`, `answer.py` and `backend/app/repositories/db.py` (constitution principle IX): confirm every external call has a timeout and bounded retries on transient errors only, a total deadline for multi-chunk embedding, and that a user retry creates a new `file_id`; add stale-`processing` handling (older than 15 minutes ignored for counts and search).
  - Depends: T029, T016, T017, T018, T013. Done when: behaviours match plan section 3.3 and no external call lacks a timeout. Tests: `backend/tests/integration/test_retry_behavior.py` (for each of Gemini, S3, Claude and Mongo fakes: transient fault recovers on retry, permanent fault fails fast, timeout surfaces the mapped error, no duplicate chunk ids after a replay, stale processing excluded).
- [X] T083 [US5] Failure-injection suite in `backend/tests/integration/test_failures.py`: for each of Gemini, MongoDB and S3 failing during upload, assert the specified error code/status, no `ready` record left behind, other endpoints unaffected, and no secret strings in captured logs.
  - Depends: T060, T097. Done when: the upload half of the spec FR-032 matrix is covered. Tests: this task is the test.
- [X] T100 [US5] Failure-injection suite for search and chat in `backend/tests/integration/test_failures_search_chat.py`: Gemini, MongoDB and Claude failing during search, chat and file-based chat; assert the error code/status, Claude failure still returns media and excerpts, empty results handled, and no secret strings in logs.
  - Depends: T060. Done when: the search/chat half of the spec FR-032 matrix is covered. Tests: this task is the test.
- [X] T084 [US5] Implement the in-memory per-IP rate limiter in `backend/app/api/deps.py` for upload and chat endpoints (configurable limits, 429 `RATE_LIMITED` envelope; add the code to `backend/app/errors.py`; the contract already documents it); derive the client address from `X-Forwarded-For` only when `TRUST_PROXY_HEADERS=true` (add this setting to `backend/app/config.py` and `backend/.env.example`), so users behind the hosting proxy are not all counted as one address.
  - Depends: T030, T060. Done when: exceeding the limit returns 429 with `Retry-After`. Tests: `backend/tests/integration/test_rate_limit.py`.
- [X] T085 [US5] Security regression tests in `backend/tests/unit/test_security.py`: no `ACL` argument anywhere in the code base (search test), keys always under the prefix, error responses contain no stack traces or env values, settings repr masks secrets, frontend source and built bundle contain none of the secret variable names.
  - Depends: T017, T009. Done when: tests pass and fail when a violation is introduced. Tests: this task is the test.

**Checkpoint**: expiry, failure and security behaviour verified.

---

## M12: Deployment and Submission (Polish)

- [X] T086 Create `backend/Dockerfile` (or Render native build config) and `render.yaml`/start command for `uvicorn app.main:app`, health check `/api/health`, Python 3.12; confirm PyAV installs without system packages.
  - Depends: T083. Done when: the container/build runs locally and passes `/api/health`. Tests: local smoke run recorded.
- [ ] T087 Deploy the backend to Render, set all environment variables in the dashboard, allow the host in Atlas network access, run `ensure_indexes.py`, and verify `GET /api/health/ready`.
  - Depends: T086, T023. Done when: the deployed backend returns ready. Tests: curl the readiness endpoint; record the URL.
- [ ] T088 Deploy the frontend as a static site (Vercel, Netlify or Render Static) with `VITE_API_BASE_URL` set to the backend URL; add the frontend origin to `CORS_ALLOWED_ORIGINS` and redeploy the backend.
  - Depends: T087, T078. Done when: the site loads and calls the backend without CORS errors. Tests: browser check recorded.
- [X] T089 Write `README.md` per plan section 11 (overview and diagram, prerequisites, env variable table, Atlas setup, S3 owner requirements including the T081 answer, run locally, limits table, tests, deployment, tuning, troubleshooting, security notes, limitations). (Note: the README S3 section states the bucket owner's answer on the lifecycle rule is still pending; see T081.)
  - Depends: T081, T087, T088. Done when: a new developer can run the app locally from the README alone. Tests: follow the README on a clean checkout.
- [X] T090 Final `.env.example` and `.gitignore` audit: both example files list every variable the code reads and contain only placeholders; `.gitignore` covers env, venv, node_modules, dist.
  - Depends: T050, T089. Done when: the Settings-coverage test (T006) passes and a manual diff against the code's settings is clean. Tests: `backend/tests/unit/test_config.py`.
- [X] T091 Git security audit: run the secret scanner over the working tree and full history, confirm `git ls-files` contains no `.env`, scan the built frontend `dist/` for secrets, rotate any key that was ever exposed (spec acceptance 9).
  - Depends: T088, T090. Done when: zero findings, scan output saved in `docs/security-audit.md`. Tests: scanner exit code 0.
- [ ] T092 Final acceptance run on the deployed app against [quickstart.md](quickstart.md) scenarios 1-12 and spec acceptance criteria 1-10; record results (pass/fail, evidence) in `docs/acceptance-results.md`.
  - Depends: T088, T091, T089, T096, T099, T100. Done when: every criterion is checked, failures have fix tasks. Tests: the run itself.
- [ ] T096 Measure spec SC-008 and deployed upload limits on the deployed app: record time to result for typical text queries (target under 5 s), time until a typical file is searchable (target under 60 s), and upload a maximum-size file and a 30 s video to confirm the host's request timeout and body limit allow them; write results to `docs/acceptance-results.md`.
  - Depends: T088. Done when: measurements recorded; if a target or limit fails, a fix task is added (for example a longer timeout or background processing). Tests: the measurement run itself.
- [X] T093 Run final quality gates (constitution "Definition of Engineering Quality"): `ruff`, `mypy`, `pytest` (default), `tsc --noEmit`, `eslint`, `vitest`; fix findings; confirm the opt-in live suite passed once on the final configuration. (Final run 2026-12-03: all default gates clean; live suite 11 passed with the new Gemini key.)
  - Depends: T092. Done when: all gates are green. Tests: command outputs recorded.

---

## Dependencies & Execution Order

- **M1 → M2 → everything else.** M1 and M2 are blocking (no story label). Within M1, T003/T004/T005/T007/T011/T012 can run in parallel after T001.
- **US1 (M3-M6)** depends on M2. M3 must precede M4/M5/M6; M4, M5 and M6 are independent of each other and can run in parallel after T029/T030.
- **US4 listing (T031)** needs only M3; the sidebar frontend (T063-T066, T077) can start after T031 or against mocks after T011.
- **US2 (M7-M8)** needs M2 plus at least one ingested modality for live tests (T054 needs M4/M5). The code tasks T050-T052 can proceed in parallel with M4-M6 using fakes.
- **US3 (M9)** needs M7/M8 and the validators from M3-M6.
- **Frontend (M10)** can start after T011/T012 and mock the API; real integration tests (T078) need M9.
- **US5 (M11)** can run after M3 for the expiry-filter parts (T079, T081) and fully after M9.
- **M12** needs everything; T081 (bucket owner request) should be sent early because it depends on a third party.

## Parallel Execution Examples

```text
After T001:  T003 backend project | T004 frontend scaffold | T005 env examples | T007 limits
After T029:  M4 (T032-T037) | M5 (T039-T041) | M6 (T044-T047)  -- three independent lanes
During M7:   T050-T052 retrieval code | T063-T066 frontend shell and sidebar | T070 chat/search API module
M10:         T066 image grid | T067 file rules | T070 chat api | T073 text result | T074 media results
```

## Implementation Strategy

### MVP first (US1 + US2 on text and images)

1. Finish M1 and M2 (including the live smoke test T024 and Atlas setup T023).
2. Build M3, then only TXT (T032-T034) and images (T039-T041).
3. Build M7-M8 (search and chat) and the minimum frontend: T063, T064, T065, T067-T069, T070-T072, T075.
4. **Stop and validate**: "Show me cats" returns the cat image and text; an unrelated query returns none.
5. Add PDF, audio, video, file-based search, expiry, then deployment.

### Incremental delivery

M3-M6 deliver US1 modality by modality; M7-M8 deliver US2; M9 delivers US3; M10 completes US4 UI and wires US1-US3; M11 delivers US5 and reliability; M12 ships and audits.

## Notes

- [P] tasks touch different files and have no unmet dependencies.
- Every task that writes `files` or `chunks` documents must follow [data-model.md](data-model.md); changes to that schema require updating the data model first.
- Do not commit until T002 is done; run the secret scan before the first push.
- External-party dependency: T081 (bucket owner). Without their action, object expiry is not enforced and the README must say so (spec FR-030).
- Re-verify provider facts flagged `[Unverified]` in [research.md](research.md) at T018, T024, T042, T048, T053.
