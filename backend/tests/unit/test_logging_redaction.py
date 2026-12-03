from __future__ import annotations

import logging

from app.config import Settings
from app.main import RedactingFilter, create_app
from tests.conftest import TEST_SECRETS


def test_filter_redacts_secrets_and_uri_password() -> None:
    flt = RedactingFilter(list(TEST_SECRETS.values()))
    text = f"calling with key {TEST_SECRETS['gemini_api_key']} and mongodb+srv://user:hunter2pass@host/db"
    out = flt.redact(text)
    assert TEST_SECRETS["gemini_api_key"] not in out
    assert "hunter2pass" not in out


def test_logger_output_is_redacted(settings: Settings, caplog) -> None:  # type: ignore[no-untyped-def]
    create_app(settings)
    with caplog.at_level(logging.INFO):
        logging.getLogger("test").info("secret %s", TEST_SECRETS["anthropic_api_key"])
    for record in caplog.records:
        assert TEST_SECRETS["anthropic_api_key"] not in record.getMessage()


def test_tracebacks_are_redacted_including_chained_causes() -> None:
    import io
    import logging

    from app.main import RedactingFilter

    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    handler.addFilter(RedactingFilter(["dbpass-secret-123"]))
    log = logging.getLogger("redaction-traceback-test")
    log.addHandler(handler)
    log.propagate = False
    try:
        try:
            raise RuntimeError("cannot connect to mongodb+srv://user:dbpass-secret-123@host/db")
        except RuntimeError as inner:
            raise ValueError("wrapped") from inner
    except ValueError:
        log.exception("step failed")
    output = stream.getvalue()
    assert "dbpass-secret-123" not in output and "Traceback" in output and "wrapped" in output


def test_install_creates_a_filtered_root_handler_when_none_exists() -> None:
    import logging

    from app.main import RedactingFilter, install_log_redaction
    from tests.conftest import make_settings

    root = logging.getLogger()
    saved_handlers, saved_filters, saved_level = list(root.handlers), list(root.filters), root.level
    root.handlers.clear()
    try:
        install_log_redaction(make_settings())
        assert root.handlers, "a handler must exist so the lastResort (unfiltered) handler is never used"
        assert all(any(isinstance(f, RedactingFilter) for f in h.filters) for h in root.handlers)
    finally:
        root.handlers[:] = saved_handlers
        root.filters[:] = saved_filters
        root.setLevel(saved_level)
