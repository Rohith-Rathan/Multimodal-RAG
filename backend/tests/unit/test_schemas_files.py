from __future__ import annotations

from pathlib import Path

import yaml  # noqa: I001  (PyYAML is a transitive dependency of uvicorn[standard])

from app.schemas.files import FileRecord, LibraryResponse

CONTRACT = (
    Path(__file__).resolve().parents[3] / "specs" / "001-multimodal-rag-app" / "contracts" / "openapi.yaml"
)


def _contract_schemas() -> dict:  # type: ignore[type-arg]
    return yaml.safe_load(CONTRACT.read_text(encoding="utf-8"))["components"]["schemas"]


def test_file_record_matches_contract_fields() -> None:
    contract = _contract_schemas()["FileRecord"]
    model_fields = set(FileRecord.model_fields)
    assert set(contract["properties"]) == model_fields
    required = set(contract["required"])
    assert required <= model_fields


def test_library_response_matches_contract_fields() -> None:
    contract = _contract_schemas()["LibraryResponse"]
    assert set(contract["properties"]) == set(LibraryResponse.model_fields)
