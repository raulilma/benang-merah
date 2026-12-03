"""Write result files that are small, stable and easy to read in a diff."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

DIGITS = 4


def rounded(value: Any, digits: int = DIGITS) -> Any:
    """Round every float, recursively, so results do not carry noise digits."""
    if isinstance(value, bool) or value is None:
        return value
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError("results must not contain NaN or infinity")
        return round(value, digits)
    if isinstance(value, dict):
        return {key: rounded(item, digits) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [rounded(item, digits) for item in value]
    return value


def _scalar(value: Any) -> bool:
    return value is None or isinstance(value, (bool, int, float, str))


def dumps(value: Any, level: int = 0) -> str:
    """Indented JSON that keeps lists of numbers or short strings on one line."""
    pad = "  " * (level + 1)
    end = "  " * level
    if isinstance(value, dict):
        if not value:
            return "{}"
        items = [
            f"{pad}{json.dumps(k, ensure_ascii=False)}: {dumps(v, level + 1)}"
            for k, v in value.items()
        ]
        return "{\n" + ",\n".join(items) + "\n" + end + "}"
    if isinstance(value, list):
        if all(_scalar(item) for item in value):
            return "[" + ", ".join(json.dumps(item, ensure_ascii=False) for item in value) + "]"
        items = [pad + dumps(item, level + 1) for item in value]
        return "[\n" + ",\n".join(items) + "\n" + end + "]"
    return json.dumps(value, ensure_ascii=False)


def write_json(path: Path, data: Any, *, compact: bool = False, digits: int = DIGITS) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    data = rounded(data, digits)
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":")) if compact else dumps(data)
    path.write_text(text + "\n", encoding="utf-8")


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def update_model(path: Path, header: dict[str, Any], model: str, entry: dict[str, Any]) -> None:
    """Store one model's entry in a results file, keeping the entries of other models."""
    models: dict[str, Any] = {}
    if path.exists():
        models = read_json(path).get("models", {})
    models[model] = entry
    write_json(path, {**header, "models": models})
