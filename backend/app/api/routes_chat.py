from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, UploadFile

from app.api.deps import get_container, rate_limit
from app.api.routes_search import file_query_hits, search_service, validate_query
from app.container import Container
from app.schemas.chat import ChatRequest, ChatResponse
from app.schemas.search import CROSS_MODAL_OFF_NOTICE
from app.services.chat import ChatService
from app.services.query_intent import requested_modalities, wants_text

router = APIRouter(tags=["chat"])


@router.post("/chat", response_model=ChatResponse, dependencies=[Depends(rate_limit)])
def chat(body: ChatRequest, container: Container = Depends(get_container)) -> ChatResponse:
    question = validate_query(body.message)
    vector = container.embedding.embed_text_query(question)
    asked_for = requested_modalities(question)  # "cat images" -> only images
    hits = search_service(container).search(vector, modalities=asked_for, relative=True)
    return ChatService(container.answer).respond(question, hits, wants_text(asked_for))


@router.post("/chat/file", response_model=ChatResponse, dependencies=[Depends(rate_limit)])
def chat_file(
    file: UploadFile = File(...),
    message: str | None = Form(None),
    container: Container = Depends(get_container),
) -> ChatResponse:
    question = validate_query(message) if message and message.strip() else None
    hits, restricted = file_query_hits(container, file, None)
    response = ChatService(container.answer).respond(question, hits)
    if restricted:
        response.notice = (
            f"{response.notice} {CROSS_MODAL_OFF_NOTICE}" if response.notice else CROSS_MODAL_OFF_NOTICE
        )
    return response
