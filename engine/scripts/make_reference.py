"""Write reference sentence embeddings with sentence-transformers.

The opt-in parity test (``pytest -m onnx``) checks that the engine's quantized
ONNX models give the same vectors, within a small tolerance, as the published
models run through sentence-transformers. This script makes those reference
vectors from the upstream repositories and commits pinned in
``benang_merah.models``. It needs torch, so it is not a project dependency;
run it once in a throwaway environment, from the ``engine`` folder:

    uv run --no-project --python 3.12 --with sentence-transformers \\
        python scripts/make_reference.py --delete-after

``--models`` limits the run to some models; entries for other models already
in the output file are kept. ``--delete-after`` removes each upstream model
from the Hugging Face cache once its vectors are written, to save disk.
"""

from __future__ import annotations

import argparse
import importlib.metadata
import json
import shutil
import sys
from pathlib import Path

ENGINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ENGINE / "src"))

from benang_merah.models import MODELS  # noqa: E402

OUT = ENGINE / "tests" / "fixtures" / "reference_vectors.json"
DECIMALS = 4

# Invented for this test, in Indonesian, Javanese and English. The first three
# say the same thing; the fourth is about something else.
SENTENCES = [
    "Sekolah perlu menyediakan ruang konseling yang nyaman supaya siswa berani bercerita.",
    "Sekolah kudu nyedhiyakake ruang konseling sing kepenak supaya siswa wani crita.",
    "Schools should offer a comfortable counselling room so students dare to talk about"
    " their problems.",
    "Jam pelajaran jangan sampai sore banget, kita juga butuh waktu buat istirahat dan main.",
]


def dump(doc: dict) -> str:
    """JSON with one line per vector, so the file stays readable and diffs stay small."""
    rows: dict[str, str] = {}

    def mark(row: list[float]) -> str:
        key = f"@row{len(rows)}@"
        rows[key] = json.dumps(row, separators=(",", ":"))
        return key

    shallow = dict(doc)
    shallow["models"] = {
        name: {**entry, "vectors": [mark(row) for row in entry["vectors"]]}
        for name, entry in sorted(doc["models"].items())
    }
    text = json.dumps(shallow, indent=1)
    for key, value in rows.items():
        text = text.replace(f'"{key}"', value)
    return text + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    onnx_models = [name for name, spec in MODELS.items() if spec.backend == "onnx"]
    parser.add_argument("--models", nargs="+", choices=onnx_models, default=onnx_models)
    parser.add_argument("--out", type=Path, default=OUT)
    parser.add_argument("--delete-after", action="store_true")
    args = parser.parse_args()

    from huggingface_hub import constants
    from sentence_transformers import SentenceTransformer

    versions = {
        package: importlib.metadata.version(package)
        for package in ("sentence-transformers", "transformers", "torch")
    }
    if args.out.exists():
        doc = json.loads(args.out.read_text(encoding="utf-8"))
        if doc["sentences"] != SENTENCES:
            parser.error(f"{args.out} was made from other sentences; delete it to start again")
    else:
        doc = {
            "note": (
                "Reference vectors from the upstream models run with sentence-transformers, "
                f"normalised and rounded to {DECIMALS} decimals. The sentences are synthetic, "
                "written for this test. Made by scripts/make_reference.py."
            ),
            "sentences": SENTENCES,
            "models": {},
        }

    for name in args.models:
        spec = MODELS[name]
        model = SentenceTransformer(
            spec.upstream, revision=spec.upstream_revision, device="cpu", trust_remote_code=False
        )
        model.max_seq_length = spec.max_tokens
        vectors = model.encode(
            [spec.prefix + s for s in SENTENCES],
            normalize_embeddings=True,
            convert_to_numpy=True,
        )
        doc["models"][name] = {
            "upstream": spec.upstream,
            "revision": spec.upstream_revision,
            "prefix": spec.prefix,
            "max_tokens": spec.max_tokens,
            "versions": versions,
            "vectors": [[round(float(x), DECIMALS) for x in row] for row in vectors],
        }
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(dump(doc), encoding="utf-8")
        print(f"{name}: {vectors.shape[0]} vectors of {vectors.shape[1]} dimensions", flush=True)
        del model
        if args.delete_after:
            folder = Path(constants.HF_HUB_CACHE) / ("models--" + spec.upstream.replace("/", "--"))
            shutil.rmtree(folder, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
