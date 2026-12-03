from __future__ import annotations

import pytest

from app.errors import CorruptFileError, NoExtractableTextError, PageCountExceededError
from app.processing.text_extract import decode_text, ensure_has_words, extract_pdf_text
from app.validation.inspect import pdf_page_count
from tests import fixture_factory as ff


def test_decode_utf8_and_bom() -> None:
    assert decode_text("héllo".encode()) == "héllo"
    assert decode_text(b"\xef\xbb\xbfhello") == "hello"


def test_non_utf8_is_corrupt_with_clear_message() -> None:
    with pytest.raises(CorruptFileError) as err:
        decode_text("café".encode("latin-1"))
    assert "UTF-8" in err.value.message


def test_no_words_rejected() -> None:
    with pytest.raises(NoExtractableTextError):
        ensure_has_words("  \n ")


def test_pdf_text_extracted_per_page() -> None:
    text = extract_pdf_text(ff.pdf_bytes(3))
    assert "page1word0" in text and "page3word59" in text


def test_image_only_pdf_has_no_text() -> None:
    with pytest.raises(NoExtractableTextError):
        ensure_has_words(extract_pdf_text(ff.image_only_pdf_bytes()), "The PDF")


def test_garbage_pdf_is_corrupt() -> None:
    with pytest.raises(CorruptFileError):
        extract_pdf_text(b"%PDF-1.4 garbage")


def test_page_limit_boundaries() -> None:
    assert pdf_page_count(ff.pdf_bytes(50, 5)) == 50
    with pytest.raises(PageCountExceededError) as err:
        pdf_page_count(ff.pdf_bytes(51, 5))
    assert err.value.details == {"max_pages": 50, "pages": 51}


def test_encrypted_and_corrupt_pdf() -> None:
    with pytest.raises(CorruptFileError) as err:
        pdf_page_count(ff.encrypted_pdf_bytes())
    assert "password" in err.value.message
    with pytest.raises(CorruptFileError):
        pdf_page_count(b"%PDF-1.4 not really")
