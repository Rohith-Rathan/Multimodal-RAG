from __future__ import annotations

from fastapi import APIRouter, Depends, File, UploadFile

from app.api.deps import get_container, rate_limit
from app.container import Container
from app.errors import UnsupportedTypeError
from app.processing.base import run_ingest
from app.schemas.files import FileRecord, LibraryResponse
from app.services.library import LibraryService
from app.validation.detect import detect, modality_from_filename, sanitize_filename
from app.validation.validators import read_capped

router = APIRouter(tags=["files"])


@router.post("/files", status_code=201, response_model=FileRecord, dependencies=[Depends(rate_limit)])
def upload_file(file: UploadFile = File(...), container: Container = Depends(get_container)) -> FileRecord:
    filename = sanitize_filename(file.filename or "")
    modality = modality_from_filename(filename)
    data = read_capped(file.file, modality)
    detected = detect(filename, data)
    pipeline = container.pipelines.get(detected.modality)
    if pipeline is None:
        raise UnsupportedTypeError(f"{detected.modality} files are not supported yet.")
    return FileRecord.from_doc(run_ingest(container, pipeline, filename, data, detected))


@router.get("/files", response_model=LibraryResponse)
def list_files(modality: str | None = None, container: Container = Depends(get_container)) -> LibraryResponse:
    return LibraryService(container.files, container.clock).list_library(modality)


@router.get("/files/{file_id}", response_model=FileRecord)
def get_file(file_id: str, container: Container = Depends(get_container)) -> FileRecord:
    return LibraryService(container.files, container.clock).get_file(file_id)
