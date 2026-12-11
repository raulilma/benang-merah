"""Where the evaluation reads data and writes results."""

from __future__ import annotations

from pathlib import Path

EVAL_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = EVAL_ROOT / "data" / "nusax"
LORAXBENCH_DIR = EVAL_ROOT / "data" / "loraxbench"
RESULTS_DIR = EVAL_ROOT / "results"
WORK_DIR = EVAL_ROOT / ".work"
SYNTHETIC_DIR = EVAL_ROOT.parent / "data" / "synthetic"
