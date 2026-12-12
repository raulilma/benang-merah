import re

import pytest

from benang_merah.models import DEFAULT_MODEL, INSTRUCTION, MODELS, get_model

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
    assert re.fullmatch(
        r"onnx/model(_quantized|_uint8|_int8|_fp16|_qint8_avx512_vnni)?\.onnx", spec.onnx.path
    )
    # The export of a large model may keep its weights in a second file next to
    # its graph (2.25 GB in all for the largest); every other download stays
    # under 1.2 GB.
    if spec.onnx_data is not None:
        assert spec.onnx_data.path == spec.onnx.path + "_data"
        assert (spec.onnx_data.repo, spec.onnx_data.revision) == (
            spec.onnx.repo,
            spec.onnx.revision,
        )
    assert spec.download_size < (2_500_000_000 if spec.onnx_data else 1_200_000_000)
    assert spec.tokenizer.path == "tokenizer.json"
    for file in spec.files:
        assert HEX40.match(file.revision), file
        assert HEX64.match(file.sha256), file
        assert file.size > 0
    assert spec.pooling in {"mean", "cls", "last"}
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
        if spec.prefix.startswith("Instruct: "):
            continue
        assert spec.prefix == ("query: " if spec.name.startswith("e5-") else "")


def test_the_instruction_is_given_in_each_models_own_format():
    # The wording is fixed in issue #147; E5 puts a space after "Query:", Qwen3 does not.
    assert MODELS["e5-large-instruct"].prefix == f"Instruct: {INSTRUCTION}\nQuery: "
    assert MODELS["qwen3-600m"].prefix == f"Instruct: {INSTRUCTION}\nQuery:"
    taking = [spec.name for spec in ONNX_MODELS if INSTRUCTION in spec.prefix]
    assert taking == ["e5-large-instruct", "qwen3-600m"]


def test_the_full_precision_export_is_the_same_model_as_e5_small():
    # Only the ONNX file differs, so the vectors differ by rounding alone (#69).
    small, other = MODELS["e5-small"], MODELS["e5-small-fp32"]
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
