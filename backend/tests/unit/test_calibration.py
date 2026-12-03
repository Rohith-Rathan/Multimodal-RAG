from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "calibrate_thresholds.py"
spec = importlib.util.spec_from_file_location("calibrate_thresholds", SCRIPT)
assert spec and spec.loader
mod = importlib.util.module_from_spec(spec)
sys.modules["calibrate_thresholds"] = mod
spec.loader.exec_module(mod)


def test_suggest_is_midpoint_of_gap() -> None:
    assert mod.suggest_threshold([0.8, 0.9], [0.5, 0.6]) == 0.7


def test_overlap_or_missing_data_gives_none() -> None:
    assert mod.suggest_threshold([0.6, 0.9], [0.7]) is None
    assert mod.suggest_threshold([], [0.5]) is None
    assert mod.suggest_threshold([0.9], []) is None


def test_score_formula() -> None:
    assert mod.score([1.0, 0.0], [1.0, 0.0]) == 1.0
    assert mod.score([1.0, 0.0], [-1.0, 0.0]) == 0.0
    assert abs(mod.score([1.0, 0.0], [0.0, 1.0]) - 0.5) < 1e-9
