"""T085: security regression tests. Each scanner is itself tested against a planted violation."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from app.config import Settings
from app.services.storage import StorageService
from tests.conftest import TEST_SECRETS, make_settings

ROOT = Path(__file__).resolve().parents[2]
APP = ROOT / "app"
FRONTEND = ROOT.parent / "frontend"
SECRET_VARIABLES = [
    "GEMINI_API_KEY",
    "ANTHROPIC_API_KEY",
    "MONGODB_URI",
    "AWS_ACCESS_KEY_ID",
    "AWS_SECRET_ACCESS_KEY",
]
ACL_PATTERN = re.compile(r"""(?:\bACL\s*=|["']ACL["']|\bPutObjectAcl\b|\bput_object_acl\b|\bGrant\w+\s*=)""")


def find_acl_usage(source: str) -> list[str]:
    return [
        m.group(0)
        for line in source.splitlines()
        if not line.lstrip().startswith("#")
        for m in ACL_PATTERN.finditer(line)
    ]


def find_variable_names(text: str) -> list[str]:
    return [name for name in SECRET_VARIABLES if name in text]


# ---- no ACL anywhere ----------------------------------------------------------------
def test_no_acl_argument_anywhere_in_the_backend_code() -> None:
    offenders = {
        str(path.relative_to(ROOT)): hits
        for path in APP.rglob("*.py")
        if (hits := find_acl_usage(path.read_text(encoding="utf-8")))
    }
    assert offenders == {}


def test_the_acl_scanner_catches_a_violation() -> None:
    assert find_acl_usage("s3.put_object(Bucket=b, Key=k, Body=d, ACL='public-read')")
    assert find_acl_usage('client.put_object(**{"ACL": "public-read"})')
    assert find_acl_usage("client.put_object_acl(Bucket=b)")
    assert not find_acl_usage("# ACL is never passed\nclient.put_object(Bucket=b, Key=k)")


# ---- keys stay under the prefix ------------------------------------------------------
@pytest.mark.parametrize("file_id", ["../../etc/passwd", "a/b", "..\\x", "x" * 50, "", "id with space"])
def test_hostile_file_ids_never_produce_a_key(settings: Settings, file_id: str) -> None:
    svc = StorageService(
        object(), bucket=settings.s3_bucket, region=settings.aws_region, prefix=settings.s3_key_prefix
    )
    with pytest.raises(ValueError):
        svc.build_key(file_id, "png")


def test_valid_keys_are_always_under_the_prefix(settings: Settings) -> None:
    svc = StorageService(
        object(), bucket=settings.s3_bucket, region=settings.aws_region, prefix=settings.s3_key_prefix
    )
    for ext in ("txt", "pdf", "png", "jpg", "webp", "mp3", "wav", "mp4"):
        key = svc.build_key("0f1af2d5-590d-4ce2-acdb-5046f5ee507b", ext)
        assert key.startswith(settings.s3_key_prefix) and key.count("/") == settings.s3_key_prefix.count("/")


# ---- settings never reveal secrets -----------------------------------------------------
def test_settings_repr_and_str_mask_every_secret(settings: Settings) -> None:
    text = repr(settings) + str(settings) + settings.model_dump_json()
    for value in TEST_SECRETS.values():
        assert value not in text


def test_a_bad_configuration_error_names_variables_but_not_values() -> None:
    from app.config import ConfigError

    with pytest.raises(ConfigError) as err:
        make_settings(top_k=999, gemini_api_key=TEST_SECRETS["gemini_api_key"])
    message = str(err.value)
    assert "TOP_K" in message and TEST_SECRETS["gemini_api_key"] not in message


# ---- error responses leak nothing ---------------------------------------------------------
def test_error_responses_have_no_stack_traces_or_environment_values() -> None:
    from fastapi.testclient import TestClient

    from app.main import create_app
    from tests.integration.conftest import NOW  # noqa: F401  (ensures the integration helpers import)

    class Exploding:
        def db_ping(self) -> None:
            raise RuntimeError(f"boom {TEST_SECRETS['mongodb_uri']} C:/internal/path")

        def __getattr__(self, name: str) -> object:
            raise RuntimeError(f"boom {TEST_SECRETS['mongodb_uri']} C:/internal/path")

    app = create_app(make_settings(), Exploding())  # type: ignore[arg-type]
    client = TestClient(app, raise_server_exceptions=False)
    for method, url in [("get", "/api/files"), ("get", "/api/health/ready"), ("get", "/api/files/abc")]:
        r = getattr(client, method)(url)
        assert r.status_code >= 400
        body = r.text
        assert "Traceback" not in body and "internal/path" not in body and 'File "' not in body
        assert not [v for v in TEST_SECRETS.values() if v in body]
        assert set(r.json()) == {"error"}


# ---- the browser never receives secrets -------------------------------------------------------
def test_frontend_source_contains_no_secret_variable_names() -> None:
    offenders = {}
    for path in (FRONTEND / "src").rglob("*"):
        if path.is_file() and path.suffix in {".ts", ".tsx", ".css", ".html"}:
            if hits := find_variable_names(path.read_text(encoding="utf-8")):
                offenders[str(path)] = hits
    assert offenders == {}
    assert find_variable_names((FRONTEND / ".env.example").read_text(encoding="utf-8")) == []


def test_built_bundle_contains_no_secret_variable_names() -> None:
    dist = FRONTEND / "dist"
    if not dist.exists():
        pytest.skip("frontend/dist not built; run `npm run build` in frontend/")
    offenders = {}
    for path in dist.rglob("*"):
        if path.is_file() and path.suffix in {".js", ".html", ".css", ".mjs"}:
            if hits := find_variable_names(path.read_text(encoding="utf-8", errors="ignore")):
                offenders[str(path.name)] = hits
    assert offenders == {}


def test_the_bundle_scanner_catches_a_leak() -> None:
    assert find_variable_names('const k = "GEMINI_API_KEY"')
    assert not find_variable_names("VITE_API_BASE_URL")
