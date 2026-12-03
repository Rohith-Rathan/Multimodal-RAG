"""Writes the backend limits to the frontend parity-test fixture.

Run from backend/: python scripts/export_limits.py
"""

from __future__ import annotations

import json
from pathlib import Path

from app.limits import public_view

TARGET = Path(__file__).resolve().parents[2] / "frontend" / "tests" / "fixtures" / "limits.json"

if __name__ == "__main__":
    TARGET.write_text(json.dumps(public_view(), indent=2) + "\n", encoding="utf-8")
    print(f"wrote {TARGET}")
