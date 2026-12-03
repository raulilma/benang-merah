from __future__ import annotations

import pytest


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption(
        "--remove-models",
        action="store_true",
        help="delete each ONNX model from the cache after its parity test, to save disk",
    )
