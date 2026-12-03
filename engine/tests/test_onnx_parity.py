"""ONNX output against published reference vectors. Opt in with ``pytest -m onnx``.

Each model is downloaded on first use (about 135 MB to 590 MB). Pass
``--remove-models`` to delete each one again after its test.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from benang_merah.download import remove_model
from benang_merah.embed import load_embedder
from benang_merah.models import MODELS

REFERENCE = json.loads(
    (Path(__file__).parent / "fixtures" / "reference_vectors.json").read_text(encoding="utf-8")
)
MIN_COSINE = 0.98

pytestmark = pytest.mark.onnx


@pytest.mark.parametrize("name", sorted(REFERENCE["models"]))
def test_onnx_matches_sentence_transformers(name: str, request: pytest.FixtureRequest) -> None:
    reference = REFERENCE["models"][name]
    spec = MODELS[name]
    assert reference["upstream"] == spec.upstream
    assert reference["revision"] == spec.upstream_revision
    assert reference["prefix"] == spec.prefix
    try:
        vectors = load_embedder(name).encode(REFERENCE["sentences"])
    finally:
        if request.config.getoption("--remove-models"):
            remove_model(spec)
    expected = np.array(reference["vectors"], dtype=np.float32)
    expected /= np.linalg.norm(expected, axis=1, keepdims=True)
    assert vectors.shape == expected.shape == (len(REFERENCE["sentences"]), spec.dim)
    cosines = np.sum(vectors * expected, axis=1)
    print(f"{name}: cosine to reference, min {cosines.min():.4f}, mean {cosines.mean():.4f}")
    assert cosines.min() >= MIN_COSINE
