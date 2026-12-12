"""ONNX output against published reference vectors. Opt in with ``pytest -m onnx``.

Each model is downloaded on first use (about 135 MB to 590 MB). Pass
``--remove-models`` to delete each one again after its parity test. The
default model is also checked for vectors that do not depend on the other
texts; that test runs first, so the model is downloaded only once.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest
from conftest import SYNTHETIC

from benang_merah.download import remove_model
from benang_merah.embed import load_embedder
from benang_merah.models import DEFAULT_MODEL, MODELS

REFERENCE = json.loads(
    (Path(__file__).parent / "fixtures" / "reference_vectors.json").read_text(encoding="utf-8")
)
MIN_COSINE = 0.98

pytestmark = pytest.mark.onnx


@pytest.mark.parametrize("name", [DEFAULT_MODEL])
def test_a_vector_does_not_depend_on_the_other_texts(name: str) -> None:
    """With the defaults a text's vector is the same, byte for byte, alone or among others.

    The 8-bit models quantise activations with one scale per model call, so in
    a batch a vector would depend on its batch mates; the engine encodes each
    text on its own instead (#28). The batch mates are the synthetic proposals,
    long and short, in three languages.
    """
    lines = (SYNTHETIC / "responses.jsonl").read_text(encoding="utf-8").splitlines()
    answers = [
        text
        for line in lines
        if line.strip()
        for text in json.loads(line)["text"].values()
        if text.strip()
    ]
    sentences = REFERENCE["sentences"]
    middle = len(answers) // 2
    embedder = load_embedder(name)
    together = embedder.encode([*answers[:middle], *sentences, *answers[middle:]])
    for index, sentence in enumerate(sentences):
        alone = embedder.encode([sentence])
        assert alone[0].tobytes() == together[middle + index].tobytes(), sentence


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
