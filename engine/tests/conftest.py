from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[2]
SYNTHETIC = REPO / "data" / "synthetic"
FIXTURES = Path(__file__).parent / "fixtures"
FIXED_TIME = datetime(2026, 12, 3, 15, 0, tzinfo=UTC)


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption(
        "--remove-models",
        action="store_true",
        help="delete each ONNX model from the cache after its parity test, to save disk",
    )


@pytest.fixture(scope="session")
def clusters_validator() -> Any:
    from jsonschema import Draft202012Validator, FormatChecker

    schema = json.loads((REPO / "schema" / "clusters.schema.json").read_text(encoding="utf-8"))
    return Draft202012Validator(schema, format_checker=FormatChecker())


@pytest.fixture(scope="session")
def accounting() -> Any:
    """The accounting check from tools/validate_json.py, so both agree by construction."""
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "validate_json", REPO / "tools" / "validate_json.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.accounting_errors
