"""Library service: per-type reservation, listing and details."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime

from app.errors import FileCountExceededError, FileNotFoundAppError
from app.limits import MAX_FILES_PER_MODALITY, public_view
from app.repositories.files_repo import FilesRepository
from app.repositories.models import FileDoc
from app.schemas.files import FileRecord, LibraryResponse
from app.validation.validators import LABELS


class LibraryService:
    def __init__(self, files: FilesRepository, clock: Callable[[], datetime]) -> None:
        self._files = files
        self._clock = clock

    def reserve(self, doc: FileDoc) -> None:
        """Insert the ``processing`` record first, then recount; roll back when over the cap.

        Counting includes this reservation, so the 21st concurrent file is rejected.
        """
        self._files.insert(doc)
        if self._files.count_active(doc.modality, self._clock()) > MAX_FILES_PER_MODALITY:
            self._files.delete(doc.file_id)
            label = LABELS[doc.modality]  # type: ignore[index]
            raise FileCountExceededError(
                f"{label} limit reached: at most {MAX_FILES_PER_MODALITY} files per type can be stored.",
                {"modality": doc.modality, "max_files": MAX_FILES_PER_MODALITY},
            )

    def list_library(self, modality: str | None = None) -> LibraryResponse:
        groups: dict[str, list[FileRecord]] = {} if modality else {m: [] for m in public_view()}
        for doc in self._files.list_ready(self._clock(), modality):
            groups.setdefault(doc.modality, []).append(FileRecord.from_doc(doc))
        return LibraryResponse(groups=groups, limits=public_view())

    def get_file(self, file_id: str) -> FileRecord:
        doc = self._files.get(file_id)
        if doc is None or doc.expires_at <= self._clock():
            raise FileNotFoundAppError("File not found. It may have expired.")
        return FileRecord.from_doc(doc)
