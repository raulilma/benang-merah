"""From responses to a ``clusters.json`` document.

Accounting follows docs/data-format.md: a response with text is a member of
exactly one group or listed once under ``unique``; a response without text
appears only in ``flags``, with the reason ``empty``. Flags never remove a
response. Duplicates and answers in an unexpected field can still join a
group; answers flagged too short or as filler carry no idea to group by, so
they are listed under ``unique`` with their flags. ``meta`` is never read, so
it cannot appear.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from importlib import metadata
from typing import Any

import numpy as np

from . import __version__
from .dictionary import Dictionary
from .embed import DEFAULT_BATCH_SIZE, Embedder
from .flags import Flag, FlagRules, flag_responses, is_filler
from .grouping import CENTRE_PRIOR, MIN_CENTRE_RESPONSES, group, response_vectors
from .keywords import class_keywords
from .machine import cpu_features, cpu_name
from .responses import InputError, Response

SCHEMA_VERSION = "1.1"
REPRESENTATIVES = 3
KEYWORDS = 5
LABEL_KEYWORDS = 3
MMR_BALANCE = 0.5
"""Weight of centrality against difference when picking extra representatives."""
# Members with these flags are shown as representatives only if nothing else is left.
_NOT_SHOWN = {"duplicate", "field_mismatch"}


@dataclass(frozen=True)
class Options:
    threshold: float | str = "auto"
    centre: bool = True
    rules: FlagRules = field(default_factory=FlagRules)
    dictionary: Dictionary | None = None
    dictionary_signal: bool = False
    batch_size: int = DEFAULT_BATCH_SIZE
    """Texts per model call. The default, 1, encodes each text on its own, so
    adding or removing an answer never changes another answer's embedding.
    Larger batches are faster, but each vector then depends slightly on the
    texts in its batch."""


def _counts(langs: Sequence[str]) -> dict[str, int]:
    counter = Counter(langs)
    return dict(sorted(counter.items(), key=lambda item: (-item[1], item[0])))


def excerpt(response: Response, dictionary: Dictionary | None) -> dict[str, Any]:
    """The author's original words first, with at most one labelled reading aid.

    The aid is the author's own Indonesian text when there is one, otherwise
    word glosses from the dictionary, otherwise nothing. Never a machine
    translation.
    """
    lang = response.original_lang
    if lang is None:
        raise ValueError(f"{response.id} has no text")
    out: dict[str, Any] = {"response_id": response.id, "lang": lang, "text": response.original_text}
    if lang != "id":
        if "id" in response.texts:
            out["gloss"] = {"lang": "id", "text": response.texts["id"], "source": "author"}
        elif dictionary is not None and lang in dictionary.languages:
            glossed = dictionary.gloss(response.original_text, lang)
            if glossed:
                out["gloss"] = {"lang": "id", "text": glossed, "source": "dictionary"}
    if response.url:
        out["url"] = response.url
    return out


def keyword_text(response: Response, dictionary: Dictionary | None) -> tuple[str, str]:
    """Text and language used for keywords: the author's Indonesian where present,
    otherwise the dictionary rendering of a local language answer, otherwise the
    original."""
    if "id" in response.texts:
        return response.texts["id"], "id"
    lang = response.original_lang or ""
    if dictionary is not None and lang in dictionary.languages:
        rendering = dictionary.substitute(response.original_text, lang)
        if rendering:
            return rendering, "id"
    return response.original_text, lang


def pick_representatives(
    rows: list[int], vectors: np.ndarray, sims: np.ndarray, langs: list[str], eligible: set[int]
) -> list[int]:
    """The medoid, then up to two more that differ from those already picked.

    Extra picks prefer an original language not shown yet, then maximise
    ``MMR_BALANCE * centrality - (1 - MMR_BALANCE) * similarity to the picks``
    (maximal marginal relevance). ``rows`` must be in earliest-first order,
    which breaks ties.
    """
    pool = [row for row in rows if row in eligible] or rows
    centre = vectors[rows].astype(np.float64).sum(axis=0)
    centre /= np.linalg.norm(centre) or 1.0
    centrality = {row: float(vectors[row] @ centre) for row in rows}
    rank = {row: position for position, row in enumerate(rows)}
    medoid = max(pool, key=lambda row: (float(sims[row, rows].sum()), -rank[row]))
    picked = [medoid]
    while len(picked) < REPRESENTATIVES:
        remaining = [row for row in pool if row not in picked]
        if not remaining:
            break
        shown = {langs[row] for row in picked}
        fresh = [row for row in remaining if langs[row] not in shown] or remaining

        def score(row: int) -> tuple[float, int]:
            redundancy = max(float(sims[row, other]) for other in picked)
            value = MMR_BALANCE * centrality[row] - (1 - MMR_BALANCE) * redundancy
            return (value, -rank[row])

        picked.append(max(fresh, key=score))
    return picked


def _label_language(langs: Sequence[str]) -> str:
    counts = Counter(langs)
    return min(counts, key=lambda lang: (-counts[lang], lang != "id", lang))


def build_document(
    responses: Sequence[Response],
    wikithon: dict[str, Any],
    embedder: Embedder,
    options: Options | None = None,
    *,
    generated_at: datetime | None = None,
) -> dict[str, Any]:
    """Group ``responses`` and return the clusters document as plain JSON data."""
    options = options or Options()
    wrong = sorted({r.wikithon for r in responses} - {wikithon["id"]})
    if wrong:
        raise InputError(
            f"responses belong to {', '.join(wrong)}, but the question is {wikithon['id']}"
        )
    flags: dict[str, Flag] = flag_responses(responses, options.rules)
    reasons = {rid: set(flag.reasons) for rid, flag in flags.items()}
    texted = sorted((r for r in responses if not r.is_empty), key=lambda r: r.order)

    # Very short text and filler carry no idea to group by: they are listed
    # under unique, with their flags, and never shape a group. A real answer
    # under a default title is grouped as usual.
    def carries_idea(response: Response) -> bool:
        if "too_short" in reasons.get(response.id, set()):
            return False
        return not all(is_filler(text, options.rules) for text in response.texts.values())

    pool = [r for r in texted if carries_idea(r)]
    left_out = [r for r in texted if not carries_idea(r)]
    langs = [r.original_lang or "" for r in pool]
    dictionary = options.dictionary

    centred = options.centre and len(pool) >= MIN_CENTRE_RESPONSES
    vectors = response_vectors(
        pool,
        embedder,
        centre=centred,
        dictionary=dictionary,
        dictionary_signal=options.dictionary_signal,
        batch_size=options.batch_size,
    )
    # A registry threshold applies to centred vectors only.
    calibrated = embedder.spec.threshold if centred else None
    grouping = group(vectors, options.threshold, calibrated)

    clusters: dict[int, list[int]] = {}
    for row, label in enumerate(grouping.labels):
        clusters.setdefault(int(label), []).append(row)  # rows are earliest first
    groups = sorted(
        (rows for rows in clusters.values() if len(rows) > 1), key=lambda g: (-len(g), g[0])
    )
    alone = [pool[rows[0]] for rows in clusters.values() if len(rows) == 1]
    unique = sorted(alone + left_out, key=lambda r: r.order)

    documents = [[keyword_text(pool[row], dictionary)[0] for row in rows] for rows in groups]
    documents.append([keyword_text(r, dictionary)[0] for r in unique])
    keywords = class_keywords(documents, top=KEYWORDS)

    eligible = {
        row for row, response in enumerate(pool) if not reasons.get(response.id, set()) & _NOT_SHOWN
    }
    out_groups: list[dict[str, Any]] = []
    for number, rows in enumerate(groups, 1):
        centre = vectors[rows].astype(np.float64).mean(axis=0)
        centre /= np.linalg.norm(centre) or 1.0
        cohesion = float(np.mean(vectors[rows] @ centre))
        reps = pick_representatives(rows, vectors, grouping.sims, langs, eligible)
        label_lang = _label_language([keyword_text(pool[row], dictionary)[1] for row in rows])
        words = keywords[number - 1]
        out_groups.append(
            {
                "id": f"g{number}",
                "label": {
                    "text": {label_lang: ", ".join(words[:LABEL_KEYWORDS])} if words else {},
                    "source": "auto",
                },
                "keywords": words,
                "size": len(rows),
                "languages": _counts([langs[row] for row in rows]),
                "cohesion": round(min(max(cohesion, -1.0), 1.0), 3),
                "borderline": grouping.borderline(rows),
                "representatives": [excerpt(pool[row], dictionary) for row in reps],
                "members": [pool[row].id for row in rows],
                "curation": {"status": "auto"},
            }
        )

    order = {r.id: r.order for r in responses}
    ordered_flags = sorted(flags.values(), key=lambda f: order[f.response_id])
    grouped = sum(len(rows) for rows in groups)
    stamp = (generated_at or datetime.now(UTC)).astimezone(UTC).replace(microsecond=0)
    settings: dict[str, Any] = {
        "backend": embedder.spec.backend,
        "texts": "mean of every non-empty text field written by the author",
        "linkage": "average",
        "centre": {
            "by": "language",
            "prior": CENTRE_PRIOR,
            "min_responses": MIN_CENTRE_RESPONSES,
            "applied": centred,
        }
        if options.centre
        else False,
        "threshold": grouping.threshold.settings(),
        "flags": options.rules.settings(),
        "dictionary_signal": options.dictionary_signal,
        "batch_size": options.batch_size,
    }
    if embedder.spec.onnx is not None:
        settings["model"] = {
            "repo": embedder.spec.onnx.repo,
            "revision": embedder.spec.onnx.revision,
            "file": embedder.spec.onnx.path,
        }
        # The 8-bit models round a little differently on different CPUs.
        settings["machine"] = {
            "cpu": cpu_name(),
            "cpu_features": cpu_features(),
            "onnxruntime": metadata.version("onnxruntime"),
        }
    if dictionary is not None:
        settings["dictionary"] = {"entries": len(dictionary.entries), "sha256": dictionary.sha256}
    return {
        "schema_version": SCHEMA_VERSION,
        "generated_at": stamp.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "generator": {
            "name": "benang-merah",
            "version": __version__,
            "embedding": embedder.name,
            "settings": settings,
        },
        "wikithon": wikithon,
        "summary": {
            "responses_total": len(responses),
            "responses_grouped": grouped,
            "responses_unique": len(unique),
            "responses_flagged": len(flags),
            "languages": _counts([r.original_lang or "" for r in texted]),
        },
        "groups": out_groups,
        "unique": [excerpt(r, dictionary) for r in unique],
        "flags": [flag.to_json() for flag in ordered_flags],
    }
