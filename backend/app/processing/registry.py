"""Maps each modality to its pipeline."""

from __future__ import annotations

from typing import Any

from app.processing.audio import AudioPipeline
from app.processing.image import ImagePipeline
from app.processing.pdf import PdfPipeline
from app.processing.txt import TxtPipeline
from app.processing.video import VideoPipeline


def default_pipelines() -> dict[str, Any]:
    return {
        "text": TxtPipeline(),
        "pdf": PdfPipeline(),
        "image": ImagePipeline(),
        "audio": AudioPipeline(),
        "video": VideoPipeline(),
    }
