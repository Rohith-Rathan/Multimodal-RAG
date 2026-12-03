# Feature Specification: Multimodal RAG App

**Feature Branch**: `001-multimodal-rag-app`

**Created**: 2026-12-03

**Status**: Draft

**Input**: User description: "Create a complete functional specification for the Multimodal RAG App: upload text, PDF, image, audio and video; search by natural language or by attaching a file; get grounded answers and media previews; library persists and expires after seven days."

## Clarifications

### Session 2026-12-03

Technical research findings are in [research.md](research.md). Decisions recorded from documented facts:

- Q: Does the embedding model accept direct audio/video/image input and keep one shared space? → A: Yes per official docs; one aggregated vector per media file, 768 dimensions, auto-normalized. Every response MUST be checked for exactly one 768-length vector.
- Q: Are task types usable for query vs document embeddings? → A: No `task_type` for this model. Text chunks are embedded as `title: <filename> | text: <chunk>`, text queries as `task: search result | query: <text>`, media and attached-file queries are sent raw with no prefix.
- Q: Do provider limits conflict with product limits? → A: No provider limit is stricter than FR-003 for audio (180 s), video (120 s) or images. Video codecs outside H264/H265/AV1/VP9 are rejected. PDFs are never sent natively (text extraction only), so the provider's 6-page PDF limit does not apply. WebP acceptance is unconfirmed (sources disagree): WebP is converted to PNG before embedding unless verified otherwise; the original stays in storage.
- Q: How are chunks and files modelled? → A: Two collections: one file record per original (used for sidebar and the 20-per-type count) and one record per embedding. Search groups hits by file; the sidebar and counts read file records only.
- Q: How are thresholds applied? → A: Score filter after vector search, with a separate configurable threshold per modality; search pre-filters on ready status and unexpired records so database expiry lag never exposes expired items.
- Q: What happens when no text is retrieved? → A: The answer service is not called; the user sees "no relevant text found" plus any media results. Retrieved text is passed as delimited, labelled source blocks, and the displayed source list comes from retrieval results, not from model output.
- Q: Is object expiry guaranteed to be exactly seven days? → A: No. Storage lifecycle expiry is day-granular, so objects may persist slightly longer than seven days; database records expire at exactly upload + 7 days and are filtered at query time.
- Q: If the lifecycle rule cannot be applied to the bucket, how is file expiry handled? → A: The project owner only holds access keys and does not own the bucket. The lifecycle rule is documented as a required setup step for the bucket owner; if it is not applied, the README states that stored-file expiry is not enforced. No user-facing notice is added beyond FR-031.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Upload and index content (Priority: P1)

A user adds files (TXT, PDF, PNG/JPG/WEBP, MP3/WAV, MP4) through a file picker or drag-and-drop. The system checks each file against the limits, stores it, indexes it, and shows it in the library with a clear status.

**Why this priority**: Nothing else works without indexed content.

**Independent Test**: Upload one valid file of each of the five types; each reaches "ready" status and appears in the library, and an invalid file is rejected with a clear message.

**Acceptance Scenarios**:

1. **Given** an empty library, **When** the user drops a valid 500 KB TXT file, **Then** the file is accepted, processed, and listed as ready.
2. **Given** a 6 MB PNG, **When** the user selects it, **Then** it is rejected before upload with a message naming the 5 MB image limit.
3. **Given** 20 images already indexed, **When** the user uploads a 21st image, **Then** it is rejected with a message that the per-type file limit is reached.
4. **Given** a 90-second audio file under 10 MB, **When** uploaded, **Then** it is rejected with a duration-limit message.
5. **Given** a file that bypasses the browser checks (direct request), **When** it exceeds a limit, **Then** the server rejects it with the same clear error.

---

### User Story 2 - Ask questions in natural language (Priority: P1)

A user types a question such as "Show me cats". The system finds relevant indexed content of any type, returns an answer written from the retrieved text (with source filenames), and shows matching images, audio and video as playable/viewable results separately from the answer.

**Why this priority**: This is the core value of the product.

**Independent Test**: With a cat image, a cat-related text, and an unrelated document indexed, ask "Show me cats" and then an unrelated question.

**Acceptance Scenarios**:

1. **Given** indexed cat content, **When** the user asks "Show me cats", **Then** relevant images/media and text excerpts with source filenames are shown.
2. **Given** relevant text chunks, **When** an answer is generated, **Then** it cites source filenames and contains only information supported by those chunks.
3. **Given** an unrelated query (e.g. "quarterly tax filing deadlines" against a pets-only library), **When** submitted, **Then** no irrelevant results are shown and the user is told nothing relevant was found.
4. **Given** relevant media but no relevant text, **When** the user queries, **Then** media results are still shown and no fabricated text answer is produced.

---

### User Story 3 - Search by attaching a file (Priority: P2)

A user attaches a file in the chat instead of (or in addition to) text, and receives similar indexed content, including across types where the embedding model supports it.

**Why this priority**: Differentiating multimodal feature, but depends on stories 1 and 2.

**Independent Test**: Attach a cat image; similar indexed images appear with previews.

**Acceptance Scenarios**:

1. **Given** indexed images, **When** the user attaches a similar image, **Then** similar indexed images are shown with previews, ranked by similarity.
2. **Given** an attached file over its limit or of unsupported type, **When** submitted, **Then** it is rejected with a clear message and nothing is stored.
3. **Given** an attached query file, **When** search runs, **Then** the attached file is not added to the library.
4. **Given** a cross-modal pairing the model supports, **When** the user attaches e.g. an image, **Then** relevant results of other types appear; for unsupported pairings the user gets a clear message or only same-type results.

---

### User Story 4 - Browse the persistent library (Priority: P2)

A sidebar lists all indexed files grouped by type, with image thumbnails in a compact grid. The list survives page refresh and shows each file once regardless of how many text chunks it has.

**Why this priority**: Gives users visibility and trust in what is indexed.

**Independent Test**: Upload a multi-chunk PDF and an image, refresh the page; the sidebar shows the PDF once and the image as a thumbnail.

**Acceptance Scenarios**:

1. **Given** a PDF producing 12 chunks, **When** the sidebar loads, **Then** it appears as one entry.
2. **Given** indexed files, **When** the page is refreshed, **Then** the same list is shown.
3. **Given** files in all five types, **When** viewing the sidebar, **Then** they are grouped by type, images in a thumbnail grid.

---

### User Story 5 - Automatic expiry (Priority: P3)

Uploaded files and their index records disappear after seven days, so the public demo library does not grow indefinitely.

**Why this priority**: Housekeeping and privacy; does not block core use.

**Independent Test**: Verify expiry timestamps are set to upload time + 7 days and that expiration rules are configured for both stored files and index records.

**Acceptance Scenarios**:

1. **Given** a newly indexed file, **When** inspected, **Then** its expiration is seven days after upload.
2. **Given** an expired record, **When** the user searches or opens the sidebar, **Then** it is never returned.
3. **Given** the supplied credentials cannot delete stored objects, **When** expiry is needed, **Then** file removal relies on a storage-side lifecycle rule, not application deletes.

---

### Edge Cases

- Empty file, zero-byte file, or corrupt file with a valid extension.
- Extension/content mismatch (e.g. an executable renamed to .png): rejected based on actual content.
- Uppercase or unusual extensions (.JPG, .jpeg); `.jpeg` treated as JPG only if explicitly confirmed (see Assumptions).
- TXT with non-UTF-8 encoding, or containing no extractable words.
- Scanned/image-only PDF with no extractable text; password-protected PDF; PDF of exactly 50 vs 51 pages.
- Files exactly at the size limit (accepted) and one byte over (rejected); audio at exactly 60 s and video at exactly 30 s.
- Text shorter than one chunk; final chunk shorter than the overlap.
- Batch upload where some files pass and some fail: valid files proceed, failures are reported per file.
- Upload of the 20th vs 21st file of a type, including concurrent uploads racing past the limit.
- Duplicate uploads of the same file name or content.
- Partial processing failure (file stored but embedding fails, or some chunks embed and others fail): no half-indexed file is searchable; the user sees a failed status and storage is not left orphaned where the system can clean it up.
- Empty query, whitespace-only query, extremely long query, query with only an attachment, query with both text and attachment.
- Query returns zero results above the threshold; query returns only media; query returns only text.
- External service failures or timeouts (embedding provider, database, object storage, answer generator): user sees a friendly retryable message, and other functions keep working.
- Answer generator unavailable but retrieval works: media and excerpts are still returned.
- Expired record whose stored file still exists (or vice versa).
- Very slow processing of large video: status shown as processing; user cannot be misled into thinking it is searchable.
- Public file URLs are visible to anyone with the link (stated to users).

## Requirements *(mandatory)*

### Functional Requirements

**Upload and validation**

- **FR-001**: Users MUST be able to add files via a file picker and via drag-and-drop, individually or several at once.
- **FR-002**: The system MUST accept only these types: TXT (.txt), PDF (.pdf), images (.png, .jpg, .webp), audio (.mp3, .wav), video (.mp4).
- **FR-003**: The system MUST enforce these limits: TXT ≤ 1 MB; PDF ≤ 10 MB and ≤ 50 pages; image ≤ 5 MB; audio ≤ 10 MB and ≤ 60 seconds; video ≤ 20 MB and ≤ 30 seconds; at most 20 files per type.
- **FR-004**: All limits in FR-003, including PDF page count and audio/video duration, MUST be enforced both in the browser (immediate feedback) and on the server (authoritative). Server validation MUST verify actual file content, not only extension or declared type.
- **FR-005**: Rejected files MUST produce a message stating which file failed and which rule was broken (type, size, duration, pages, or count) and the allowed value. Rejection of one file MUST NOT block valid files in the same batch.
- **FR-006**: The system MUST show per-file status (validating, uploading, processing, ready, failed) during and after upload.

**Storage**

- **FR-007**: The original file MUST be stored in the designated object storage under the key `rag-demo/<your-name>/<random-id>.<extension>`, with a non-guessable random id and the correct content type set. No access-control-list parameters may be sent.
- **FR-008**: The system MUST compute the public URL of the stored file in the prescribed format and persist it with the record.

**Processing**

- **FR-009**: For TXT, the system MUST extract the text, split it into chunks of approximately 500 words with 50 words of overlap, and create one embedding per chunk.
- **FR-010**: For PDF, the system MUST extract text, reject documents over 50 pages, and chunk and embed as in FR-009.
- **FR-011**: For images, the system MUST create a 768-dimension embedding directly from the image, without requiring a separately generated caption.
- **FR-012**: For audio, the system MUST create a 768-dimension embedding directly from the audio after validating duration and provider-specific input constraints.
- **FR-013**: For video, the system MUST create a 768-dimension embedding directly from the video after validating duration and provider-specific input constraints, including any frame or length limits of the embedding model.
- **FR-014**: All embeddings, for every type and for queries, MUST come from the single mandated embedding model at 768 dimensions so all types are comparable.

**Persistence**

- **FR-015**: For each record the system MUST persist: file id, original filename, type, MIME type, file size, public URL, embedding, text content (where applicable), chunk index (where applicable), upload timestamp, expiration timestamp, and processing status.
- **FR-016**: One original file MAY have many chunk records sharing one file id. The library view MUST list each original file exactly once.
- **FR-017**: A file MUST NOT be searchable until it is fully indexed (all chunks embedded and stored). A failed file MUST be marked failed and excluded from search.

**Search and answers**

- **FR-018**: The system MUST search all five types using vector similarity with cosine distance over a 768-dimension index.
- **FR-019**: For a text query, the system MUST embed the query, retrieve the top-K most similar records, drop those below a configurable similarity threshold, and return the rest. Both K and the threshold MUST be configurable without code changes.
- **FR-020**: A query with no results above the threshold MUST return an explicit "nothing relevant found" outcome and no irrelevant items.
- **FR-021**: The system MUST generate a natural-language answer from retrieved text chunks only, naming source filenames for the statements it makes. When retrieved text does not support an answer, it MUST say so instead of inventing content. A text answer MUST NOT be generated when no text chunks pass the threshold.
- **FR-022**: Retrieved images, audio and video MUST be returned separately from the generated answer text so media results appear even when no answer is generated or the answer service fails.
- **FR-023**: Users MUST be able to attach one file to a chat message. The system MUST validate it by the FR-003 rules, embed it, and return similar indexed content with previews. The attached file MUST NOT be added to the library.
- **FR-024**: File-based search MUST support cross-modal matching for the pairings the embedding model is verified to support (see Technical Verification), and MUST give clear feedback for pairings that are not supported.
- **FR-025**: Search results MUST show source filename, type, similarity ranking, and (for text) the relevant excerpt.

**Library and previews**

- **FR-026**: A sidebar MUST list all indexed files grouped by type, with images in a compact thumbnail grid, loaded from stored records so it persists across page refresh.
- **FR-027**: Images MUST render as thumbnails; audio and video MUST be playable with the browser's native controls; text results MUST show an excerpt and source filename.
- **FR-028**: The interface MUST be usable on desktop and mobile screen widths.

**Expiration**

- **FR-029**: Each record MUST carry an expiration of seven days after upload. Expired records MUST be removed from the database automatically and MUST never appear in search or library results.
- **FR-030**: Stored original files MUST be expired by a storage-side lifecycle rule. The application MUST NOT depend on the ability to delete stored objects. The configuration for that rule MUST be documented as an operator step for the bucket owner (the project owner holds only access keys). If the rule is not applied, the README MUST state that stored-file expiry is not enforced.
- **FR-031**: Users MUST be told that uploaded files are publicly accessible by link and are deleted after seven days.

**Error handling**

- **FR-032**: The system MUST handle, with user-friendly, non-leaking messages: unsupported file, oversize file, duration violation, page-count violation, file-count violation, embedding-service failure, database failure, storage failure, answer-service failure, and empty results.
- **FR-033**: External calls MUST have timeouts and bounded retries. A failure in one file or one service MUST NOT corrupt or hide other data, and failed uploads MUST leave no searchable partial record.

**Security and operations**

- **FR-034**: No credentials may be present in the frontend, source control or logs; configuration (including the uploader name, bucket, region, thresholds, K, limits) MUST come from the environment.
- **FR-035**: Frontend and backend MUST be deployable separately and the deployed application MUST support all flows above.

### Requirements Needing Technical Verification

These MUST be confirmed against current official provider documentation before planning is finalized; they are not assumed.

**Status (2026-12-03)**: answered from documentation in [research.md](research.md): TV-01, TV-02, TV-03 (documented shared space; real pairing quality still measured in tasks T053/T054), TV-05, TV-08 (library choices), TV-09 (media embedded whole; 30 s/60 s caps). Still needing live confirmation: TV-04 (threshold calibration), TV-06 (bucket access, URL format) and TV-07 (index and TTL on the real cluster).

- **TV-01**: Exact input limits of the embedding model per modality (max audio and video length, supported audio/video formats and codecs, max image size/dimensions, max video frames, max tokens per text input), and how these compare with the product limits in FR-003. Where provider limits are stricter, the stricter limit applies and the spec must be amended.
- **TV-02**: Whether the embedding model accepts audio and video directly as inputs with the currently available API, and whether MP3, WAV and MP4 are accepted as-is or need conversion.
- **TV-03**: Which cross-modal pairings (text→image/audio/video, image→image/audio/video, etc.) produce meaningful rankings in one shared space, and whether query vs document task types or instructions are required.
- **TV-04**: Behaviour of 768-dimension output (whether truncated vectors need re-normalisation) and typical cosine score ranges per modality; the default similarity threshold must be calibrated empirically and may differ by modality, which could require per-modality thresholds.
- **TV-05**: Availability, exact model identifier and API requirements of the target answer-generation model (initially `claude-haiku-5-5`).
- **TV-06**: Whether supplied storage credentials can write under the prescribed prefix without ACLs, whether the bucket serves objects publicly as expected, and whether a lifecycle rule can be applied by the operator (credentials are assumed unable to delete).
- **TV-07**: That the hosted database tier supports the required vector index (768 dims, cosine), TTL expiry on the expiration field, and combined filtering of expired/failed records.
- **TV-08**: How to reliably determine audio and video duration, and PDF page count, server-side before sending to the embedding service.
- **TV-09**: Whether multi-chunk media (e.g. long audio) needs splitting, since only whole-file embedding is specified.

### Key Entities

- **File**: One uploaded original. Attributes: file id, filename, type, MIME type, size, public URL, upload time, expiration time, status, chunk count.
- **Indexed Record**: One searchable embedding belonging to a file: embedding, optional text content, optional chunk index. A text/PDF file has many; media files have one.
- **Query**: A user request consisting of text, an attached file, or both. Not persisted as library content.
- **Search Result**: A retrieved record with source file, similarity score, excerpt or media reference.
- **Answer**: Generated text grounded in retrieved chunks with cited source filenames, separate from media results.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A user can upload at least one valid file of each of the five types and see all five listed as ready in the library.
- **SC-002**: 100% of uploaded originals are retrievable from storage and 100% of ready files have their embeddings persisted.
- **SC-003**: Asking "Show me cats" against a library containing cat content returns at least one relevant item in the top results, with no irrelevant items shown.
- **SC-004**: In a library of unrelated content, an unrelated query returns zero results and a clear "nothing relevant found" message.
- **SC-005**: Attaching an image returns similar indexed images with previews; in a test set, a visually matching image appears in the top 3.
- **SC-006**: 100% of over-limit or unsupported files (by size, duration, pages, count, type) are rejected with a message identifying the broken rule, on both the browser and direct server requests.
- **SC-007**: After a page refresh the library shows the same files, each exactly once, grouped by type.
- **SC-008**: Typical text queries show results or an empty-result message within 5 seconds; a typical valid file becomes searchable within 60 seconds of upload.
- **SC-009**: Every factual statement in a generated answer is attributed to a retrieved source filename; none is unsupported in a review of the test queries.
- **SC-010**: Every record carries an expiration seven days after upload, and expired items never appear in any result.
- **SC-011**: A scan of the repository and its history finds zero credentials, and the frontend bundle contains none.
- **SC-012**: The deployed application passes all of the above checks.

## Assumptions

- Single shared public library with no user accounts or authentication; all users see all files (consistent with public, seven-day demo files).
- `<your-name>` in the storage path is supplied by configuration by the project owner.
- `.jpeg` files are treated as JPG; MIME type and content must agree.
- Per-type limit counts are global across the library (20 per type, not per user), and expired files free their slot.
- Duplicate uploads are allowed and treated as separate files.
- Image/audio/video files each yield a single whole-file embedding; no splitting of media.
- Scanned PDFs without extractable text are rejected with a message (no OCR).
- Default top-K and similarity threshold are set empirically per TV-04 and are configurable.
- Answers are generated only from text chunks; media results never feed the answer service.
- The words "type" and "modality" are used interchangeably; "modality" is the canonical term in the plan and data model.
- Embedding model, vector database, object storage, frontend and backend technologies are fixed by the project constitution and are not re-decided here.
- Out of scope: authentication, user-specific libraries, editing or deleting files from the UI, OCR, speech transcription, conversation memory across sessions, and any paid infrastructure beyond the mandated services.
