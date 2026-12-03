# Quickstart: Validation Guide

**Feature**: [spec.md](spec.md) | **Plan**: [plan.md](plan.md) | **Contract**: [contracts/openapi.yaml](contracts/openapi.yaml) | **Data model**: [data-model.md](data-model.md)

This guide describes how to prove the feature works once implemented. It contains no implementation code.

## Prerequisites

- Python 3.12, Node 20, accounts and keys for Gemini, Anthropic, MongoDB Atlas, and AWS credentials with `s3:PutObject` on the authorized prefix.
- Bucket owner has applied: public-read policy on the prefix; (optional) 7-day lifecycle rule.
- Atlas: database user, network access, and the vector index created from `backend/scripts/vector_index.json`; run `backend/scripts/ensure_indexes.py` for TTL and standard indexes.
- `backend/.env` and `frontend/.env` created from the `.env.example` files (never committed).
- Fixtures in `backend/tests/fixtures`: a cat image (PNG), a second similar cat image, a WebP image, a short cat-related TXT, a multi-page PDF, a short MP3 and WAV, a short MP4, and over-limit samples (6 MB image, 90 s audio, 40 s video, 51-page PDF).

## Run

1. Start the backend (FastAPI, port 8000) and confirm `GET /api/health` returns `ok` and `GET /api/health/ready` returns 200.
2. Start the frontend (Vite dev server) with `VITE_API_BASE_URL` pointing at the backend.

## Validation scenarios

| # | Scenario | Steps | Expected |
|---|---|---|---|
| 1 | Upload each modality (spec AC1-3) | Upload one TXT, PDF, PNG, MP3 (or WAV), MP4 | All reach `ready`; originals fetchable anonymously from `s3_url`; `chunks` hold 768-length vectors; PDF shows one sidebar entry |
| 2 | Storage rules | Inspect an object | Key is `<prefix><uuid>.<ext>`, correct ContentType, no ACL used |
| 3 | Text search (AC4) | Ask "Show me cats" | Cat image/text shown with filenames and previews; answer cites filenames |
| 4 | Unrelated query (AC5) | Ask an unrelated question | No results; "No relevant content found"; Claude not called |
| 5 | File search (AC6) | Attach a cat image in chat | Similar indexed images with previews; attached file absent from library |
| 6 | Limits (AC7) | Try each over-limit sample and a 21st file of one type | Each rejected with the specific message, in browser and via direct API call |
| 7 | Persistence (AC8) | Refresh the page | Same sidebar contents, each file once |
| 8 | Failure handling | Run with a wrong Gemini key / unreachable Mongo / denied S3 (test config) | Friendly error code; no `ready` record left; other features still work |
| 9 | Answer outage | Use an invalid Anthropic key | Media and excerpts still returned; `answer_error` set |
| 10 | Expiry | Inspect `expires_at`; confirm TTL index exists | `uploaded_at + 7 days`; expired items never returned |
| 11 | Secrets (AC9) | Run the secret scan on working tree and history; inspect built frontend bundle | No credentials found |
| 12 | Deployment (AC10) | Repeat scenarios 1, 3, 4, 5, 6, 7 on the deployed URLs | All pass |

## Live-verification items to record in research.md

WebP accepted directly or conversion required; 30 s video and 60 s audio not truncated; score distributions per modality and cross-modal pair, with the chosen thresholds; cosine score formula observed; public-read URL format on the real bucket; pinned versions of `google-genai` and `anthropic`.
