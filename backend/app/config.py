"""Typed, environment-only configuration. Secrets never leave the backend."""

from __future__ import annotations

from functools import lru_cache

from pydantic import Field, SecretStr, ValidationError
from pydantic_settings import BaseSettings, SettingsConfigDict

EMBEDDING_MODEL = "gemini-embedding-2"
EMBEDDING_DIMENSIONS = 768


class ConfigError(RuntimeError):
    """Raised when required configuration is missing or invalid.

    The message names variables only, never their values.
    """


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore", case_sensitive=False
    )

    # Secrets (required)
    gemini_api_key: SecretStr
    anthropic_api_key: SecretStr
    mongodb_uri: SecretStr
    aws_access_key_id: SecretStr
    aws_secret_access_key: SecretStr

    # Required non-secret
    s3_key_prefix: str

    # Defaults
    claude_model: str = "claude-haiku-5-5"
    mongodb_db: str = "multimodal_rag"
    aws_region: str = "ap-south-1"
    s3_bucket: str = "alumnx-rag-demo-media"
    cors_allowed_origins: str = "http://localhost:5173"
    trust_proxy_headers: bool = False
    rate_limit_per_minute: int = Field(default=30, ge=1)
    top_k: int = Field(default=8, ge=1, le=20)
    overfetch: int = Field(default=3, ge=1, le=10)
    similarity_threshold_text: float = Field(default=0.82, ge=0.0, le=1.0)
    similarity_threshold_image: float = Field(default=0.76, ge=0.0, le=1.0)
    similarity_threshold_audio: float = Field(default=0.765, ge=0.0, le=1.0)
    similarity_threshold_video: float = Field(default=0.79, ge=0.0, le=1.0)
    # Text queries: an image/audio/video hit must also score within this margin of the best hit of its
    # own type. 0 turns the rule off. Scores of related and unrelated media overlap, so a fixed
    # threshold alone cannot separate them.
    relative_margin_media: float = Field(default=0.025, ge=0.0, le=0.2)
    cross_modal_enabled: bool = True
    file_ttl_days: int = Field(default=7, ge=1)

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.cors_allowed_origins.split(",") if o.strip()]

    def threshold_for(self, modality: str) -> float:
        """Similarity threshold for a result modality (pdf shares the text threshold)."""
        mapping = {
            "text": self.similarity_threshold_text,
            "pdf": self.similarity_threshold_text,
            "image": self.similarity_threshold_image,
            "audio": self.similarity_threshold_audio,
            "video": self.similarity_threshold_video,
        }
        return mapping[modality]

    def secret_values(self) -> list[str]:
        """All secret strings, used by the log redaction filter."""
        values = [
            self.gemini_api_key,
            self.anthropic_api_key,
            self.mongodb_uri,
            self.aws_access_key_id,
            self.aws_secret_access_key,
        ]
        return [v.get_secret_value() for v in values if v.get_secret_value()]


def load_settings(**overrides: object) -> Settings:
    """Load settings; on failure raise ConfigError naming only the offending variables."""
    try:
        return Settings(**overrides)  # type: ignore[arg-type]
    except ValidationError as exc:
        names = sorted({str(err["loc"][0]).upper() for err in exc.errors() if err.get("loc")})
        raise ConfigError(f"Invalid or missing configuration: {', '.join(names)}") from None


@lru_cache
def get_settings() -> Settings:
    return load_settings()
