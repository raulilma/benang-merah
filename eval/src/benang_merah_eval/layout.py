"""Positions on a flat picture, before and after the engine centres each language.

Before it groups proposals, the engine subtracts each language's mean vector
(``centre_by_language`` in ``benang_merah.grouping``), so proposals sit closer
by idea than by language. The language lens of the demo site shows that step.
This module writes its data, ``site/data/layout.json``, with two sets:

* ``synthetic``: every proposal of the synthetic Wikithon that the engine
  embeds (with text, not too short, not only filler), with its id and original
  language. Vectors come from the engine's ``response_vectors``, without and
  with centring, as ``build_document`` calls it. Groups and text stay in
  ``synthetic.clusters.json``, which the site joins by id.
* ``nusax``: the same NusaX test sentences in all twelve languages, each text
  a proposal of its own and centred over exactly these texts, with its text
  for hover cards. The sentences are drawn with a fixed seed from those whose
  twelve versions together are no longer than the median, so the cards and
  the file stay short.

The projection is t-SNE with the cosine distance, which keeps each point's
nearest neighbours near, as the engine's grouping sees them. On these vectors
a linear projection (PCA) did not: it showed the synthetic proposals more
clustered by language than their vectors are, and broke up the NusaX
translations that sit together. The "before" picture starts from PCA; the
"after" picture starts from the "before" one, without early exaggeration, so
points tend to keep their place unless their neighbours change. Each picture
is centred and scaled to a root mean square radius of 1, the "after" picture
is turned onto the "before" one (orthogonal Procrustes), and both are scaled
together to fit between -1 and 1. The file also says, for each picture, how
many of each point's nearest neighbours in the engine's vectors stay its
neighbours on the picture.

Everything is deterministic: a fixed seed, the engine's one text per model
call, coordinates rounded to 3 decimals, and a fixed date unless
``SOURCE_DATE_EPOCH`` is set.

Usage, from eval/ (the model must be downloaded already, or downloadable)::

    uv run python -m benang_merah_eval.layout
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections import Counter
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
import sklearn  # type: ignore[import-untyped]
from benang_merah import __version__ as engine_version
from benang_merah.embed import Embedder
from benang_merah.flags import FlagRules, flag_responses, is_filler
from benang_merah.grouping import CENTRE_PRIOR, MIN_CENTRE_RESPONSES, response_vectors
from benang_merah.responses import Response, load_responses
from sklearn.manifold import TSNE  # type: ignore[import-untyped]

from benang_merah_eval import engine
from benang_merah_eval.nusax import LANGUAGE_NAMES, LANGUAGES, Split, attribution, load_split
from benang_merah_eval.paths import DATA_DIR, EVAL_ROOT, SYNTHETIC_DIR
from benang_merah_eval.texts import item_vectors, items

REPOSITORY = EVAL_ROOT.parent
OUTPUT = REPOSITORY / "site" / "data" / "layout.json"
SEED = 20261203
"""The evaluation's fixed seed: it draws the NusaX sentences and seeds t-SNE."""
SENTENCES = 24
PERPLEXITY = 10.0
"""Roughly how many close neighbours each point weighs: a NusaX sentence has
twelve versions, and a group of synthetic proposals a handful of members."""
ITERATIONS = 1000
NEIGHBOURS = 5
DIGITS = 3
INLINE = 80
"""Objects of plain values up to this many characters are written on one line."""
THREADS = 4
FIXED_TIME = datetime(2026, 12, 11, tzinfo=UTC)
"""The date in the file unless SOURCE_DATE_EPOCH is set, so a rerun gives the same bytes."""

ABOUT = (
    "Positions on a flat picture of the engine's vectors, before and after it subtracts "
    "each language's mean vector (centre_by_language in benang_merah.grouping). "
    "synthetic: every proposal of the synthetic Wikithon that the engine embeds; its id "
    "matches a response id in synthetic.clusters.json, which holds the groups and the "
    "text. nusax: the same NusaX test sentences in all twelve languages, each text a "
    "proposal of its own. x and y lie between -1 and 1; the axes and the orientation "
    "mean nothing. neighbours compares each point's five nearest neighbours in the "
    "vectors with its five nearest on the picture."
)


def caution(dim: int) -> str:
    """One line for the site to show next to the picture."""
    return (
        f"Distances on a flat picture of {dim} dimensions are only approximate: nearby "
        "points are mostly near for the engine too, but gaps and cloud sizes mean little."
    )


def embedded(responses: Sequence[Response], rules: FlagRules | None = None) -> list[Response]:
    """The proposals the engine embeds, earliest first, as ``build_document`` picks them.

    A proposal without text, flagged too short, or holding only filler carries
    no idea to group by, so the engine lists it as a unique voice without
    embedding it.
    """
    rules = rules or FlagRules()
    flags = flag_responses(responses, rules)

    def carries_idea(response: Response) -> bool:
        flag = flags.get(response.id)
        if flag is not None and "too_short" in flag.reasons:
            return False
        return not all(is_filler(text, rules) for text in response.texts.values())

    texted = sorted((r for r in responses if not r.is_empty), key=lambda r: r.order)
    return [r for r in texted if carries_idea(r)]


def choose_sentences(split: Split, count: int, seed: int = SEED) -> list[int]:
    """Positions of ``count`` sentences that every language has, drawn with a fixed seed.

    Only sentences whose twelve versions together are no longer than the
    median are drawn, so hover cards and the file stay short.
    """
    if split.languages != LANGUAGES:
        raise ValueError(f"the {split.name} split does not have all twelve NusaX languages")
    complete = [p for p in range(len(split)) if all(split.texts[lang][p] for lang in LANGUAGES)]
    lengths = {p: sum(len(split.texts[lang][p]) for lang in LANGUAGES) for p in complete}
    median = float(np.median(list(lengths.values())))
    eligible = [p for p in complete if lengths[p] <= median]
    if count > len(eligible):
        raise ValueError(f"asked for {count} sentences, only {len(eligible)} are short enough")
    rng = np.random.default_rng(seed)
    return sorted(int(p) for p in rng.choice(eligible, size=count, replace=False))


def _tsne(vectors: np.ndarray, init: np.ndarray | str, exaggeration: float) -> np.ndarray:
    perplexity = min(PERPLEXITY, (len(vectors) - 1) / 3)
    model = TSNE(
        n_components=2,
        perplexity=perplexity,
        early_exaggeration=exaggeration,
        max_iter=ITERATIONS,
        metric="cosine",
        method="exact",
        init=init,
        random_state=SEED,
    )
    found: np.ndarray = model.fit_transform(vectors.astype(np.float64))
    return found.astype(np.float64)


def _standard(positions: np.ndarray) -> np.ndarray:
    """Centred, with a root mean square distance of 1 from the centre."""
    centred = positions - positions.mean(axis=0)
    radius = float(np.sqrt((centred**2).sum(axis=1).mean()))
    return centred / (radius or 1.0)


def turn_onto(moving: np.ndarray, fixed: np.ndarray) -> np.ndarray:
    """``moving`` turned, and mirrored if that fits better, onto ``fixed``.

    This is orthogonal Procrustes: the rotation or reflection that brings
    ``moving`` closest to ``fixed`` in the least squares sense.
    """
    u, _, vt = np.linalg.svd(moving.T @ fixed)
    turned: np.ndarray = moving @ (u @ vt)
    return turned


def pictures(before: np.ndarray, after: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Two-dimensional positions for the vectors before and after centring, aligned."""
    if len(before) != len(after) or len(before) < 4:
        raise ValueError("need the same four or more points before and after")
    start = _tsne(before, "pca", 12.0)
    first = _standard(start)
    second = turn_onto(_standard(_tsne(after, start.copy(), 1.0)), first)
    scale = max(float(np.abs(first).max()), float(np.abs(second).max())) or 1.0
    return first / scale, second / scale


def _nearest(distances: np.ndarray, k: int) -> np.ndarray:
    masked = distances.copy()
    np.fill_diagonal(masked, np.inf)
    nearest: np.ndarray = np.argsort(masked, axis=1, kind="stable")[:, :k]
    return nearest


def _cosine(vectors: np.ndarray) -> np.ndarray:
    unit = vectors.astype(np.float64)
    unit /= np.linalg.norm(unit, axis=1, keepdims=True)
    distances: np.ndarray = 1.0 - unit @ unit.T
    return distances


def _euclidean(positions: np.ndarray) -> np.ndarray:
    differences = positions[:, None, :] - positions[None, :, :]
    distances: np.ndarray = np.sqrt((differences**2).sum(axis=-1))
    return distances


def _share(nearest: np.ndarray, labels: np.ndarray) -> float:
    return float((labels[nearest] == labels[:, None]).mean())


def _chance(labels: np.ndarray) -> float:
    """The share of other points with the same label, over all points."""
    counts = np.array(list(Counter(labels.tolist()).values()), dtype=np.float64)
    n = len(labels)
    return float((counts * (counts - 1)).sum() / (n * (n - 1)))


def neighbours(
    vectors: dict[str, np.ndarray],
    positions: dict[str, np.ndarray],
    labels: dict[str, np.ndarray],
) -> dict[str, Any]:
    """How the picture keeps each point's nearest neighbours, before and after centring.

    ``kept``: the share of each point's nearest neighbours in the vectors
    (cosine) that are also among its nearest on the picture. For every label,
    such as the language, the share of nearest neighbours with the same label
    in the vectors and on the picture, and the share that chance would give.
    """
    n = len(next(iter(labels.values())))
    k = min(NEIGHBOURS, n - 1)
    out: dict[str, Any] = {"count": k, "kept": {}}
    found: dict[str, dict[str, np.ndarray]] = {}
    for state in ("before", "after"):
        in_vectors = _nearest(_cosine(vectors[state]), k)
        on_picture = _nearest(_euclidean(positions[state]), k)
        found[state] = {"vectors": in_vectors, "picture": on_picture}
        kept = [len(set(a) & set(b)) / k for a, b in zip(in_vectors, on_picture, strict=True)]
        out["kept"][state] = float(np.mean(kept))
    for name, label in labels.items():
        out[name] = {
            where: {state: _share(found[state][where], label) for state in ("before", "after")}
            for where in ("vectors", "picture")
        }
        out[name]["chance"] = _chance(label)
    return out


def _points(
    rows: Sequence[dict[str, Any]], before: np.ndarray, after: np.ndarray
) -> list[dict[str, Any]]:
    return [
        {**row, "before": [float(x) for x in b], "after": [float(x) for x in a]}
        for row, b, a in zip(rows, before, after, strict=True)
    ]


def synthetic_set(embedder: Embedder, responses: Sequence[Response], source: str) -> dict[str, Any]:
    pool = embedded(responses)
    if len(pool) < 4:
        raise ValueError(f"{source}: the engine embeds only {len(pool)} proposals")
    centred = len(pool) >= MIN_CENTRE_RESPONSES
    vectors = {
        "before": response_vectors(pool, embedder, centre=False),
        "after": response_vectors(pool, embedder, centre=centred),
    }
    langs = np.array([r.original_lang or "" for r in pool])
    before, after = pictures(vectors["before"], vectors["after"])
    counts = sorted(Counter(langs.tolist()).items(), key=lambda item: (-item[1], item[0]))
    return {
        "source": source,
        "note": "Synthetic: invented proposals written for this repository, not real ones.",
        "centred": centred,
        "points_total": len(pool),
        "languages": dict(counts),
        "neighbours": neighbours(vectors, {"before": before, "after": after}, {"language": langs}),
        "points": _points([{"id": r.id, "lang": r.original_lang} for r in pool], before, after),
    }


def nusax_set(embedder: Embedder, split: Split, count: int) -> dict[str, Any]:
    chosen = items(split, choose_sentences(split, count), LANGUAGES)
    if len(chosen) < MIN_CENTRE_RESPONSES:
        raise ValueError(
            f"{len(chosen)} texts are too few: the engine centres {MIN_CENTRE_RESPONSES} or more"
        )
    vectors = {
        "before": item_vectors(embedder, chosen, "raw"),
        "after": item_vectors(embedder, chosen, "centred"),
    }
    before, after = pictures(vectors["before"], vectors["after"])
    labels = {
        "language": np.array([item.lang for item in chosen]),
        "sentence": np.array([item.sentence for item in chosen]),
    }
    return {
        "source": f"NusaX {split.name} split, {count} sentences in {len(LANGUAGES)} languages",
        "attribution": attribution(),
        "centred": True,
        "sentences": count,
        "points_total": len(chosen),
        "neighbours": neighbours(vectors, {"before": before, "after": after}, labels),
        "points": _points(
            [{"id": item.sentence, "lang": item.lang, "text": item.text} for item in chosen],
            before,
            after,
        ),
    }


def generated_at() -> datetime:
    epoch = os.environ.get("SOURCE_DATE_EPOCH")
    return datetime.fromtimestamp(int(epoch), UTC) if epoch else FIXED_TIME


def _shown(path: Path) -> str:
    try:
        return path.resolve().relative_to(REPOSITORY).as_posix()
    except ValueError:
        return path.name


def build(
    embedder: Embedder,
    responses: Sequence[Response],
    responses_source: str,
    split: Split,
    sentences: int = SENTENCES,
    stamp: datetime | None = None,
) -> dict[str, Any]:
    """The whole layout document, as plain JSON data."""
    synthetic = synthetic_set(embedder, responses, responses_source)
    nusax = nusax_set(embedder, split, sentences)
    return {
        "about": ABOUT,
        "caution": caution(embedder.dim),
        "generated_at": (stamp or generated_at()).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "generator": {
            "script": "eval/src/benang_merah_eval/layout.py",
            "engine": engine_version,
            "scikit_learn": sklearn.__version__,
        },
        "model": engine.model_card(embedder.name),
        "method": {
            "vectors": "the engine's response vectors, one text per model call",
            "centring": {
                "function": "benang_merah.grouping.centre_by_language",
                "prior": CENTRE_PRIOR,
                "min_responses": MIN_CENTRE_RESPONSES,
            },
            "projection": "t-SNE",
            "metric": "cosine",
            "gradient": "exact",
            "perplexity": PERPLEXITY,
            "iterations": ITERATIONS,
            "seed": SEED,
            "start": {
                "before": "PCA, early exaggeration 12",
                "after": "the before picture, no early exaggeration",
            },
            "alignment": (
                "each picture centred and scaled to a root mean square radius of 1, "
                "the after picture turned onto the before picture (orthogonal Procrustes), "
                "both scaled together to fit between -1 and 1"
            ),
            "digits": DIGITS,
        },
        "languages": {code: LANGUAGE_NAMES[code] for code in LANGUAGES},
        "synthetic": synthetic,
        "nusax": nusax,
    }


def _rounded(value: Any) -> Any:
    if isinstance(value, float):
        return round(value, DIGITS) + 0.0  # + 0.0 turns -0.0 into 0.0
    if isinstance(value, dict):
        return {key: _rounded(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_rounded(item) for item in value]
    return value


def dumps(value: Any, level: int = 0, key: str | None = None) -> str:
    """Indented JSON with each point on one line, so a change reads well in a diff."""
    pad, end = "  " * (level + 1), "  " * level
    inline = json.dumps(value, ensure_ascii=False, separators=(", ", ": "))
    if isinstance(value, dict) and value:
        if len(inline) <= INLINE and not any(isinstance(v, (dict, list)) for v in value.values()):
            return inline
        rows = [
            f"{pad}{json.dumps(k, ensure_ascii=False)}: {dumps(v, level + 1, k)}"
            for k, v in value.items()
        ]
        return "{\n" + ",\n".join(rows) + "\n" + end + "}"
    if key == "points" and isinstance(value, list) and value:
        rows = [pad + json.dumps(row, ensure_ascii=False, separators=(",", ":")) for row in value]
        return "[\n" + ",\n".join(rows) + "\n" + end + "]"
    return inline


def write(path: Path, document: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(dumps(_rounded(document)) + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--model", default=engine.default_model(), help="registry model")
    parser.add_argument("--cache-dir", help="model cache folder (default: the engine's)")
    parser.add_argument("--responses", type=Path, default=SYNTHETIC_DIR / "responses.jsonl")
    parser.add_argument("--nusax-dir", type=Path, default=DATA_DIR, help="NusaX data folder")
    parser.add_argument("--sentences", type=int, default=SENTENCES, help="NusaX sentences")
    parser.add_argument("-o", "--output", type=Path, default=OUTPUT)
    args = parser.parse_args(argv)
    embedder = engine.load(args.model, args.cache_dir, threads=THREADS)
    document = build(
        embedder,
        load_responses(args.responses),
        _shown(args.responses),
        load_split("test", args.nusax_dir),
        args.sentences,
    )
    write(args.output, document)
    print(f"{_shown(args.output)}: {args.output.stat().st_size:,} bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
