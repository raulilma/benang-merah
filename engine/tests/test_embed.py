import hashlib
import json
import os
import subprocess
import sys
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from benang_merah.download import OfflineError
from benang_merah.embed import (
    DEFAULT_BATCH_SIZE,
    HashEmbedder,
    OnnxEmbedder,
    hash_features,
    load_embedder,
    read_safetensors,
)
from benang_merah.models import MODELS

# First 16 hex digits of the SHA-256 of one hash vector, rounded. See the test below.
HASH_GOLDEN = "5041f456340ab7a2"

TEXTS = [
    "Sekolah perlu ruang BK yang nyaman dan tidak menakutkan.",
    "Ruang BK di sekolah harus nyaman, jangan menakutkan.",
    "Kantin sekolah sebaiknya menjual makanan sehat.",
    "",
    "   ",
]


@pytest.fixture(scope="module")
def embedder() -> HashEmbedder:
    loaded = load_embedder("hash")
    assert isinstance(loaded, HashEmbedder)
    return loaded


def test_shape_type_and_unit_rows(embedder):
    vectors = embedder.encode(TEXTS)
    assert embedder.name == "hash"
    assert vectors.shape == (len(TEXTS), embedder.dim)
    assert vectors.dtype == np.float32
    np.testing.assert_allclose(np.linalg.norm(vectors, axis=1), 1.0, rtol=1e-6)


def test_shared_words_are_closer_than_other_topics(embedder):
    a, b, c = embedder.encode(TEXTS[:3])
    assert a @ b > a @ c + 0.2


def test_texts_without_words_share_one_fixed_vector(embedder):
    empty, spaces, punctuation = embedder.encode(["", "   ", "?!"])
    np.testing.assert_array_equal(empty, spaces)
    np.testing.assert_array_equal(empty, punctuation)
    assert np.count_nonzero(empty) == 1


def test_batch_size_does_not_change_results(embedder):
    np.testing.assert_array_equal(
        embedder.encode(TEXTS, batch_size=1), embedder.encode(TEXTS, batch_size=64)
    )


def test_each_text_is_encoded_on_its_own_by_default():
    sizes = []

    class Recording(HashEmbedder):
        def _encode(self, texts, batch_size):
            sizes.append(batch_size)
            return super()._encode(texts, batch_size)

    Recording(MODELS["hash"]).encode(TEXTS)
    assert DEFAULT_BATCH_SIZE == 1
    assert sizes == [1]


def test_no_texts_gives_an_empty_matrix(embedder):
    assert embedder.encode([]).shape == (0, embedder.dim)


def test_input_checks(embedder):
    with pytest.raises(TypeError):
        embedder.encode("one string")
    with pytest.raises(TypeError):
        embedder.encode(["text", None])
    with pytest.raises(ValueError):
        embedder.encode(["text"], batch_size=0)


def test_features_are_case_and_width_insensitive():
    assert hash_features("SEKOLAH") == hash_features("sekolah")
    fullwidth = "".join(chr(ord(c) + 0xFEE0) for c in "sekolah")
    assert hash_features(fullwidth) == hash_features("sekolah")
    assert hash_features("ab")["c:<ab"] == 1


def test_hash_words_keep_their_vowel_signs():
    """In Balinese and Javanese script the vowel signs are combining marks."""
    assert [k for k in hash_features("ꦱꦼꦏꦺꦴꦭꦃ ᬩᬮᬶ") if k.startswith("w:")] == [
        "w:ꦱꦼꦏꦺꦴꦭꦃ",
        "w:ᬩᬮᬶ",
    ]


def test_vectors_are_stable_across_processes(embedder):
    """Python's hash() is salted per process; the hash backend must not depend on it."""
    code = (
        "import json, sys; from benang_merah.embed import load_embedder; "
        "print(json.dumps(load_embedder('hash').encode(sys.argv[1:]).tolist()))"
    )
    env = {**os.environ, "PYTHONHASHSEED": "12345"}
    out = subprocess.run(
        [sys.executable, "-c", code, *TEXTS[:2]], env=env, check=True, capture_output=True
    ).stdout
    np.testing.assert_array_equal(
        np.array(json.loads(out), dtype=np.float32), embedder.encode(TEXTS[:2])
    )


def test_hash_vectors_do_not_change_by_accident(embedder):
    """Pins the hash backend: if this fails, test expectations built on it may move too."""
    vector = embedder.encode(["Sekolah perlu ruang BK yang nyaman."])[0]
    digest = hashlib.sha256(np.round(vector, 4).astype("<f4").tobytes()).hexdigest()
    assert digest[:16] == HASH_GOLDEN


def test_unknown_model_name():
    with pytest.raises(ValueError, match="unknown embedding model"):
        load_embedder("gpt")


def test_onnx_model_missing_offline_raises(tmp_path, monkeypatch):
    monkeypatch.setenv("BENANG_MERAH_OFFLINE", "1")
    with pytest.raises(OfflineError, match="network access is turned off"):
        load_embedder("e5-small", cache_dir=tmp_path)
    assert not any(tmp_path.iterdir())


def test_threads_must_be_positive(tmp_path):
    with pytest.raises(ValueError, match="threads"):
        load_embedder("e5-small", cache_dir=tmp_path, threads=0)


def test_read_safetensors(tmp_path):
    weight = np.arange(6, dtype="<f4").reshape(2, 3)
    bias = np.array([0.5, -0.5], dtype="<f4")
    header = {
        "__metadata__": {"format": "pt"},
        "linear.weight": {"dtype": "F32", "shape": [2, 3], "data_offsets": [0, 24]},
        "linear.bias": {"dtype": "F32", "shape": [2], "data_offsets": [24, 32]},
    }
    raw = json.dumps(header).encode()
    path = tmp_path / "dense.safetensors"
    path.write_bytes(len(raw).to_bytes(8, "little") + raw + weight.tobytes() + bias.tobytes())
    tensors = read_safetensors(path)
    np.testing.assert_array_equal(tensors["linear.weight"], weight)
    np.testing.assert_array_equal(tensors["linear.bias"], bias)

    header["linear.bias"]["dtype"] = "F16"
    raw = json.dumps(header).encode()
    path.write_bytes(len(raw).to_bytes(8, "little") + raw + weight.tobytes() + bias.tobytes())
    with pytest.raises(ValueError, match="expected F32"):
        read_safetensors(path)


def test_importing_downloads_nothing(tmp_path):
    env = {
        **os.environ,
        "BENANG_MERAH_CACHE": str(tmp_path),
        "HF_ENDPOINT": "http://127.0.0.1:9",
    }
    code = "import benang_merah, benang_merah.embed, benang_merah.models, benang_merah.download"
    subprocess.run([sys.executable, "-c", code], env=env, check=True)
    assert list(Path(tmp_path).iterdir()) == []


class RecordingSession:
    """Stands in for ONNX Runtime: each token's state holds its id and position."""

    def __init__(self) -> None:
        self.feeds: list[dict[str, np.ndarray]] = []

    def run(self, outputs: list[str], feeds: dict[str, np.ndarray]) -> list[np.ndarray]:
        self.feeds.append(feeds)
        ids = feeds["input_ids"]
        hidden = np.zeros((*ids.shape, 4), dtype=np.float32)
        hidden[..., 0] = ids
        hidden[..., 1] = np.arange(ids.shape[1])
        hidden[..., 2] = 1.0
        return [hidden]


def decoder(pooling: str) -> tuple[OnnxEmbedder, RecordingSession]:
    """An ONNX embedder around a session that records what it is given, like a
    decoder with a key and value cache, and a tokenizer of one token per word."""
    session = RecordingSession()
    embedder = object.__new__(OnnxEmbedder)
    embedder.spec = replace(MODELS["e5-small"], pooling=pooling, dim=4, prefix="")
    embedder._session = session
    embedder._inputs = {name: np.int64 for name in ("input_ids", "attention_mask", "position_ids")}
    embedder._cache = {"past_key_values.0.key": (np.float32, [0, 2, 0, 3])}
    embedder._output = "last_hidden_state"
    embedder._pad = 0
    embedder._dense = None
    embedder._tokenizer = SimpleNamespace(
        encode_batch=lambda texts: [
            SimpleNamespace(ids=[len(word) for word in text.split()]) for text in texts
        ]
    )
    return embedder, session


def test_a_decoder_gets_positions_and_an_empty_cache_and_pools_its_last_token():
    embedder, session = decoder("last")
    vectors = embedder.encode(["a bbb cc", "dddd"], batch_size=2)
    feeds = session.feeds[0]
    assert feeds["position_ids"].tolist() == [[0, 1, 2], [0, 0, 0]]
    assert feeds["attention_mask"].tolist() == [[1, 1, 1], [1, 0, 0]]
    assert feeds["past_key_values.0.key"].shape == (2, 2, 0, 3)
    # The last real token: "cc" at position 2, and "dddd" at position 0, not a pad.
    for vector, state in zip(vectors, ([2, 2, 1, 0], [4, 0, 1, 0]), strict=True):
        expected = np.array(state, dtype=np.float32)
        assert np.allclose(vector, expected / np.linalg.norm(expected))
    # One text at a time gives the same vectors.
    assert np.allclose(embedder.encode(["a bbb cc", "dddd"]), vectors)


def test_the_first_token_and_the_mean_are_pooled_as_before():
    embedder, _ = decoder("cls")
    first = embedder.encode(["a bbb cc"])[0]
    assert np.allclose(first, np.array([1, 0, 1, 0]) / np.sqrt(2))
    embedder, _ = decoder("mean")
    mean = embedder.encode(["a bbb cc"])[0]
    expected = np.array([2, 1, 1, 0], dtype=np.float32)
    assert np.allclose(mean, expected / np.linalg.norm(expected))
