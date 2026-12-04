from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, UploadFile

from app.api.deps import get_container, rate_limit
from app.container import Container
from app.errors import EmptyQueryError, InvalidRequestError, QueryTooLongError
from app.limits import LIMITS
from app.schemas.search import (
    CROSS_MODAL_OFF_NOTICE,
    NO_RESULTS_NOTICE,
    SearchRequest,
    SearchResponse,
    SearchResult,
)
from app.services.query_file import QueryFileService, same_modality_group
from app.services.query_intent import requested_modalities
from app.services.vector_search import SearchHit, VectorSearchService

router = APIRouter(tags=["search"])
MAX_QUERY_CHARS = 1000


def validate_query(query: str) -> str:
    text = query.strip()
    if not text:
        raise EmptyQueryError("Type a question or search phrase.")
    if len(text) > MAX_QUERY_CHARS:
        raise QueryTooLongError(f"Queries can be at most {MAX_QUERY_CHARS} characters.")
    return text


def validate_top_k(top_k: int | None) -> int | None:
    if top_k is not None and not 1 <= top_k <= 20:
        raise InvalidRequestError("top_k must be between 1 and 20.")
    return top_k


def search_service(container: Container) -> VectorSearchService:
    return VectorSearchService(container.chunks, container.files, container.settings, container.clock)


@router.post("/search", response_model=SearchResponse, dependencies=[Depends(rate_limit)])
def search(body: SearchRequest, container: Container = Depends(get_container)) -> SearchResponse:
    query = validate_query(body.query)
    top_k = validate_top_k(body.top_k)
    if body.modality is not None and body.modality not in LIMITS:
        raise InvalidRequestError("Unknown modality filter.")
    vector = container.embedding.embed_text_query(query)
    # An explicit modality filter wins; otherwise a file type named in the query limits the search.
    asked_for = None if body.modality else requested_modalities(query)
    hits = search_service(container).search(
        vector, top_k, body.modality, modalities=asked_for, relative=True
    )
    return SearchResponse(
        results=[SearchResult.from_hit(h) for h in hits], notice=None if hits else NO_RESULTS_NOTICE
    )


def file_query_hits(
    container: Container, upload: UploadFile, top_k: int | None
) -> tuple[list[SearchHit], bool]:
    """Embed an attached file and search with it. Returns (hits, cross_modal_disabled)."""
    query = QueryFileService(container.embedding, container.pipelines).embed_upload(
        upload.filename or "", upload.file
    )
    restrict = None if container.settings.cross_modal_enabled else same_modality_group(query.modality)
    hits = search_service(container).search(query.vector, validate_top_k(top_k), modalities=restrict)
    return hits, restrict is not None


@router.post("/search/file", response_model=SearchResponse, dependencies=[Depends(rate_limit)])
def search_file(
    file: UploadFile = File(...),
    top_k: int | None = Form(None),
    container: Container = Depends(get_container),
) -> SearchResponse:
    hits, restricted = file_query_hits(container, file, top_k)
    notice = CROSS_MODAL_OFF_NOTICE if restricted else None
    if not hits:
        notice = f"{NO_RESULTS_NOTICE} {notice}" if notice else NO_RESULTS_NOTICE
    return SearchResponse(results=[SearchResult.from_hit(h) for h in hits], notice=notice)
