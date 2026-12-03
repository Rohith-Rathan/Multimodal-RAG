from __future__ import annotations

import pytest

from app.config import Settings, load_settings

TEST_SECRETS = {
    "gemini_api_key": "gem-secret-1234567890",
    "anthropic_api_key": "ant-secret-1234567890",
    "mongodb_uri": "mongodb+srv://user:dbpass-secret@cluster.example.net/?retryWrites=true",
    "aws_access_key_id": "AKIATESTSECRET12345",
    "aws_secret_access_key": "aws-secret-key-1234567890",
}


def make_settings(**overrides: object) -> Settings:
    values: dict[str, object] = {
        **TEST_SECRETS,
        "s3_key_prefix": "rag-demo/tester/",
        "cors_allowed_origins": "http://localhost:5173",
        "_env_file": None,
    }
    values.update(overrides)
    return load_settings(**values)


@pytest.fixture
def settings() -> Settings:
    return make_settings()
