<!--
Sync Impact Report (temporary; remove before commit)
- Version change: (unversioned template) -> 1.0.0
- Modified principles: none renamed (initial adoption; 13 principles defined)
- Added sections: Project Purpose, Core Principles I-XIII, Technology Restrictions,
  Security Requirements, Architecture Standards, Testing Standards,
  Definition of Engineering Quality, Governance
- Removed sections: none
- Deferred items:
  - TODO(FILE_LIMITS): assignment file-type/size limits were not supplied; the numeric values
    must be recorded in the feature spec and in backend config before implementation.
  - TODO(CLAUDE_MODEL_VERIFY): claude-haiku-5-5 availability/API requirements must be verified
    against current official Anthropic documentation before implementation (see
    Technology Restrictions).
  - TODO(UPLOAD_PREFIX_NAME): "<your-name>" in the S3 prefix is a configuration value to be set.
-->
# Multimodal RAG App Constitution

## Project Purpose

Build a production-quality multimodal Retrieval-Augmented Generation (RAG) application. Users
upload text, PDF, image, audio and video files, then search and chat with that content through
natural-language queries and file-based similarity search. Original files live in AWS S3;
embeddings and metadata live in MongoDB Atlas; Gemini produces all embeddings; Claude produces
all conversational answers.

## Core Principles

### I. Strict Technology Compliance
The mandated stack (React, Vite, TypeScript, Python, FastAPI, Google Gemini Embedding 2,
MongoDB Atlas Vector Search, AWS S3, Anthropic Claude) MUST NOT be replaced, supplemented or
bypassed by alternative providers or frameworks. Rationale: the assignment is graded against
this exact stack.

### II. Modular Architecture
File validation, file processing, embedding generation, storage, vector retrieval, chat
orchestration and API routes MUST each live in separate modules with explicit interfaces.
Routes MUST contain no business logic; modules MUST be testable in isolation with mocks.

### III. Multimodal Coverage
The system MUST support exactly five modalities: TXT, PDF, images, audio and video. Each
modality MUST have a dedicated processing path that feeds the shared embedding pipeline.

### IV. Shared Embedding Space
Every modality MUST be embedded with `gemini-embedding-2` at 768 output dimensions so that
cross-modal retrieval is meaningful. Queries and documents MUST use the same model and
dimensionality. Gemini MUST be the only embedding provider.

### V. Data Integrity
Original files MUST be stored in S3. Embeddings and searchable metadata (including S3 key,
modality, filename, size, MIME type and chunk/segment info) MUST be stored in MongoDB. A record
MUST NOT be searchable unless both its S3 object and its embedding were written; failures MUST
leave no orphaned objects or documents (clean up or mark as failed).

### VI. Security
API keys and secrets MUST exist only on the backend. `.env` files MUST NOT be committed.
Credentials MUST NOT be logged. AWS ACL parameters MUST NOT be used. Uploads MUST go only to the
authorized `rag-demo/<your-name>/` prefix. See Security Requirements.

### VII. File Validation
All assignment limits (allowed types, size limits, per-modality constraints) MUST be enforced on
both frontend (for UX) and backend (for authority). Unsupported or oversized files MUST be
rejected with clear, specific, user-facing errors. The backend MUST NOT trust client-declared
MIME types or extensions alone; it MUST verify content.

### VIII. Retrieval Quality
Retrieval MUST use MongoDB Atlas cosine vector search. A configurable similarity threshold MUST
filter results so unrelated items never appear; an empty result MUST be a valid outcome. Both
text-to-media and media-to-media (file-based) search MUST be supported.

### IX. Reliability
The system MUST handle Gemini, Anthropic, MongoDB and S3 failures, timeouts, malformed files and
partial processing failures. External calls MUST have timeouts and bounded retries with backoff.
Errors MUST return structured responses without leaking internals.

### X. Testing (NON-NEGOTIABLE)
Unit tests, API integration tests and end-to-end acceptance tests MUST exist and pass before a
feature is considered complete. See Testing Standards.

### XI. Maintainability
Python code MUST use type hints; TypeScript MUST use strict mode. Names MUST be clear, UI
components reusable, behavior documented, and all configuration environment-based with no
hard-coded secrets, bucket names, regions or thresholds in logic.

### XII. Deployment Readiness
Frontend and backend MUST be independently buildable and deployable, communicating only via the
documented HTTP API with environment-configured base URLs and CORS origins.

### XIII. Assignment Compliance and Simplicity
No unnecessary infrastructure, paid services or alternative embedding providers may be added.
Any new dependency or service MUST be justified in writing against the assignment scope.

## Technology Restrictions

- **Frontend**: React + Vite + TypeScript only.
- **Backend**: Python + FastAPI only.
- **Embeddings**: Google Gemini `gemini-embedding-2`, 768 dimensions, sole provider. No
  sentence-transformers, OpenAI, Cohere, Voyage or local embedding models.
- **Vector DB**: MongoDB Atlas with Atlas Vector Search, 768 dimensions, cosine similarity. No
  FAISS, Pinecone, Chroma, pgvector or similar.
- **File storage**: AWS S3, region `ap-south-1`, bucket `alumnx-rag-demo-media`, prefix
  `rag-demo/<your-name>/` (name supplied via configuration).
- **LLM**: Anthropic Claude, initial target `claude-haiku-5-5`, used only for answer generation,
  never for embeddings. Model availability and API requirements MUST be verified against current
  official Anthropic documentation before implementation, and the model ID MUST be configurable.
- Gemini Embedding 2 API details (input limits per modality, task types, normalization of
  truncated 768-dim output) MUST likewise be verified against current official Google
  documentation before implementation.

## Security Requirements

- Secrets (Gemini, Anthropic, MongoDB, AWS) are loaded from environment variables on the backend
  only; the frontend MUST NOT receive or embed them. Only non-secret values may use `VITE_`
  variables.
- `.env` and credential files MUST be listed in `.gitignore`; a `.env.example` with placeholder
  values MUST be provided.
- Logs MUST redact credentials, tokens and presigned-URL signatures.
- S3 writes MUST omit ACL parameters, MUST be restricted to the authorized prefix, and object
  keys MUST be server-generated (never raw user-supplied paths) to prevent path traversal and
  overwrites.
- Presigned or proxied S3 access for the frontend MUST be time-limited.
- Backend MUST validate file type by content, enforce size limits before full processing, and
  sanitize filenames and metadata.
- CORS MUST allow only configured origins. Error responses MUST NOT expose stack traces or
  secrets.

## Architecture Standards

- Backend layout separates: `api/routes`, `validation`, `processing` (per modality),
  `embeddings` (Gemini client), `storage` (S3), `vectorstore` (MongoDB), `chat` (Claude
  orchestration), `config` and `schemas`.
- External services are accessed through thin, injectable client wrappers so they can be mocked.
- Ingestion flow: validate -> store original in S3 -> process -> embed -> persist embedding and
  metadata in MongoDB -> report status. Each step reports success or failure explicitly.
- Chat flow: embed query (Gemini) -> vector search (MongoDB, thresholded) -> build context ->
  generate answer (Claude) with source references. If no results pass the threshold, the answer
  MUST state that no relevant content was found rather than hallucinate.
- The Atlas vector index definition (768 dims, cosine) MUST be version-controlled as
  documentation or script.
- API contracts MUST be typed (Pydantic models on the backend, TypeScript types on the frontend)
  and kept consistent.
- Frontend separates API client, state, and presentational components; it shows upload progress,
  validation errors, and source previews for retrieved results.

## Testing Standards

- **Unit tests**: validation rules, per-modality processing, similarity-threshold filtering,
  config loading, key generation and prefix enforcement. External services mocked.
- **API integration tests**: FastAPI endpoints for upload, search (text and file) and chat,
  covering success, validation rejection, oversized files, and simulated Gemini, Anthropic,
  MongoDB and S3 failures.
- **End-to-end acceptance tests**: for each of the five modalities, upload then retrieve; verify
  text-to-media and media-to-media search, cross-modal retrieval, unrelated-query rejection by
  threshold, and a chat answer citing sources.
- Tests MUST NOT require committing real credentials; live-service tests MUST be opt-in and
  clearly marked.
- A defect fix MUST include a regression test.

## Definition of Engineering Quality

Work is complete only when:
1. It complies with every principle and technology restriction above.
2. All five modalities function end to end, with files in S3 and 768-dim embeddings in MongoDB.
3. Validation, threshold filtering and failure handling are demonstrably working.
4. Unit, integration and acceptance tests pass.
5. No secrets are present in code, history, logs or the frontend bundle.
6. Types, linting and formatting checks pass (mypy or pyright, ruff, `tsc --noEmit`, eslint).
7. README documents setup, environment variables, index creation, run, test and deployment
   steps for both frontend and backend.
8. Frontend and backend deploy independently from documented configuration.

## Governance

This constitution supersedes other project practices. Every spec, plan, task list and code
review MUST verify compliance; any deviation MUST be recorded with justification and approved
before merge.

**Amendments** require a written proposal stating the change and rationale, an updated Sync
Impact Report, and a migration plan for affected specs, plans and code. Technology Restrictions
may only be relaxed through an explicit MAJOR amendment.

**Versioning** follows semantic versioning: MAJOR for backward-incompatible removals or
redefinitions of principles or technology mandates; MINOR for new principles or materially
expanded guidance; PATCH for clarifications and wording fixes.

**Compliance review** occurs at plan approval, before each merge, and before final submission.

**Version**: 1.0.0 | **Ratified**: 2026-12-03 | **Last Amended**: 2026-12-03
