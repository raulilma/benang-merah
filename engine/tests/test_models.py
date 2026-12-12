import re

import pytest

from benang_merah.models import DEFAULT_MODEL, MODELS, get_model

HEX40 = re.compile(r"^[0-9a-f]{40}$")
HEX64 = re.compile(r"^[0-9a-f]{64}$")
ONNX_MODELS = [spec for spec in MODELS.values() if spec.backend == "onnx"]


def test_default_model_is_registered():
    assert DEFAULT_MODEL in MODELS
    assert MODELS[DEFAULT_MODEL].backend == "onnx"


def test_names_match_keys():
    for name, spec in MODELS.items():
        assert spec.name == name
        assert re.fullmatch(r"[a-z0-9][a-z0-9-]*", name)


def test_at_least_four_onnx_candidates():
    assert len(ONNX_MODELS) >= 4


@pytest.mark.parametrize("spec", ONNX_MODELS, ids=lambda s: s.name)
def test_onnx_entries_are_pinned(spec):
    assert HEX40.match(spec.upstream_revision)
    assert spec.upstream and spec.licence in {"MIT", "Apache-2.0"}
    assert spec.onnx is not None and spec.tokenizer is not None
    assert re.fullmatch(r"onnx/model(_quantized|_uint8|_int8|_fp16)?\.onnx", spec.onnx.path)
    assert spec.download_size < 1_000_000_000
    assert spec.tokenizer.path == "tokenizer.json"
    for file in spec.files:
        assert HEX40.match(file.revision), file
        assert HEX64.match(file.sha256), file
        assert file.size > 0
    assert spec.pooling in {"mean", "cls"}
    assert spec.dim > 0 and spec.max_tokens > 0
    assert spec.threshold is None or 0.0 < spec.threshold < 1.0


def test_dense_layer_only_where_the_model_has_one():
    assert MODELS["labse"].dense is not None
    assert [s.name for s in ONNX_MODELS if s.dense is not None] == ["labse"]


def test_16_bit_exports_skip_the_layer_fusions():
    for spec in ONNX_MODELS:
        if spec.onnx.path.endswith("_fp16.onnx"):
            assert spec.graph_optimization == "basic"


def test_e5_models_use_the_query_prefix():
    for spec in ONNX_MODELS:
        assert spec.prefix == ("query: " if spec.name.startswith("e5-") else "")


@pytest.mark.parametrize("name", ["e5-small-fp32", "e5-small-fp16"])
def test_other_exports_of_e5_small_are_the_same_model(name):
    # Only the ONNX file differs, so the vectors differ by rounding alone (#69).
    small, other = MODELS["e5-small"], MODELS[name]
    assert other.onnx.repo == small.onnx.repo and other.onnx.revision == small.onnx.revision
    assert other.onnx.path != small.onnx.path
    assert other.tokenizer == small.tokenizer
    for field in ("dim", "pooling", "prefix", "max_tokens", "upstream", "upstream_revision"):
        assert getattr(other, field) == getattr(small, field), field
    assert other.licence == small.licence


def test_hash_entry_needs_no_files():
    spec = MODELS["hash"]
    assert spec.backend == "hash"
    assert spec.files == ()
    assert spec.download_size == 0


def test_download_size_adds_up():
    spec = MODELS["e5-small"]
    assert spec.download_size == spec.onnx.size + spec.tokenizer.size


def test_unknown_model_lists_the_choices():
    with pytest.raises(ValueError, match="e5-small"):
        get_model("no-such-model")


def test_every_onnx_model_has_reference_vectors():
    import json
    from pathlib import Path

    fixture = Path(__file__).parent / "fixtures" / "reference_vectors.json"
    reference = json.loads(fixture.read_text(encoding="utf-8"))
    assert sorted(reference["models"]) == sorted(spec.name for spec in ONNX_MODELS)
    for name, entry in reference["models"].items():
        assert len(entry["vectors"]) == len(reference["sentences"])
        assert all(len(row) == MODELS[name].dim for row in entry["vectors"])
