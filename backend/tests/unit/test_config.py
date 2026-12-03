from __future__ import annotations

from pathlib import Path

import pytest

from app.config import ConfigError, Settings, load_settings
from tests.conftest import TEST_SECRETS, make_settings


def test_defaults(settings: Settings) -> None:
    assert settings.claude_model == "claude-haiku-5-5"
    assert settings.aws_region == "ap-south-1"
    assert settings.s3_bucket == "alumnx-rag-demo-media"
    assert settings.top_k == 8 and settings.file_ttl_days == 7
    assert settings.cors_origins == ["http://localhost:5173"]


def test_missing_secret_names_variable_only(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("MONGODB_URI", raising=False)
    values = {k: v for k, v in TEST_SECRETS.items() if k != "mongodb_uri"}
    with pytest.raises(ConfigError) as err:
        load_settings(**values, s3_key_prefix="rag-demo/tester/", _env_file=None)
    text = str(err.value)
    assert "MONGODB_URI" in text
    for secret in values.values():
        assert secret not in text


def test_secrets_masked_in_repr(settings: Settings) -> None:
    text = repr(settings) + str(settings)
    for secret in TEST_SECRETS.values():
        assert secret not in text


@pytest.mark.parametrize(
    "prefix", ["other/tester/", "rag-demo/tester", "rag-demo/", "rag-demo/../x/", "rag-demo/<your-name>/"]
)
def test_invalid_prefix_rejected(prefix: str) -> None:
    with pytest.raises(ConfigError) as err:
        make_settings(s3_key_prefix=prefix)
    assert "S3_KEY_PREFIX" in str(err.value)


def test_threshold_range_validated() -> None:
    with pytest.raises(ConfigError) as err:
        make_settings(similarity_threshold_text=1.5)
    assert "SIMILARITY_THRESHOLD_TEXT" in str(err.value)


def test_threshold_for_modality(settings: Settings) -> None:
    assert settings.threshold_for("pdf") == settings.similarity_threshold_text
    assert settings.threshold_for("video") == settings.similarity_threshold_video


def test_env_example_covers_every_setting() -> None:
    example = (Path(__file__).resolve().parents[2] / ".env.example").read_text(encoding="utf-8")
    missing = [name for name in Settings.model_fields if name.upper() not in example]
    assert missing == []
