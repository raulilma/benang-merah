"""From responses to a ``clusters.json`` document.

Accounting follows docs/data-format.md: a response with text is a member of
exactly one group or listed once under ``unique``; a response without text
appears only in ``flags``, with the reason ``empty``. Flags never remove a
response. Duplicates and proposals in an unexpected field can still join a
group; proposals flagged too short or as filler carry no idea to group by, and
the model cannot read proposals flagged ``unreadable_script``, so they are
listed under ``unique`` with their flags. ``meta`` is never read, so it
cannot appear.

The model reads each text through ``matching.matching_text`` (Balinese,
Javanese, Lontara and Makasar script in Latin letters), and only the fields
it can read; excerpts always quote what the author wrote.

Nothing is quoted before it is screened (``screen.py``). What looks like
personal data, a link or a word from the needs_care list is masked in every
excerpt, a screened proposal represents its group only when no other member
can, and it gives no words to keywords or labels. When the screen finds
something only in the Latin reading of a script, or a text or title has
script it cannot read word by word (``unscreened_script``), or a text or
title was too long to read in full (``too_long``), the excerpt quotes no word
of that proposal.
Direction controls are left out of every quote, so it shows in the order it
was screened in. Excerpts are cut to ``EXCERPT_CHARS`` characters, well
within what the model reads, so text the model never read cannot ride into
a quote.

For each group the result records each member's language and its mean
similarity to the other members, and for each unique voice the engine
compared, the group it is closest to on average and that similarity, so a
curator can see which proposals may belong elsewhere.

The result also says whether the proposals the engine compared look no more
alike than chance (``chance.py``): a note on how far to trust the groups,
which changes none of them. And when the duplicate check stops at its limit on
work (``duplicates.py``), the summary says how many proposals it did not check.

For each proposal it compared, the result also points to its closest
proposals in other languages (``neighbours.py``), by id, language and
similarity, never with their words. A proposal it did not compare, because
it is empty, too short, only filler or in a script the model cannot read,
neither has nor is a neighbour, and a duplicate is not one when the proposal
it repeats can be.

With a dictionary, the result also carries ``glosses``: the dictionary's
reading aid for every proposal that may be quoted, whether the result quotes
it or not, so whoever shows a proposal can show its reading aid too. A
proposal flagged by the screening rules gets none, as it gets no quote.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from importlib import metadata
from typing import Any

import numpy as np

from . import __version__, chance
from .dictionary import Dictionary
from .embed import DEFAULT_BATCH_SIZE, Embedder
from .flags import (
    SCREENING,
    Flag,
    FlagRules,
    check_duplicates,
    copy_sets,
    flag_responses,
    is_filler,
    screened_fields,
)
from .grouping import CENTRE_PRIOR, MIN_CENTRE_RESPONSES, group, response_vectors
from .keywords import class_keywords_with_languages, name_like
from .machine import cpu_features, cpu_name
from .matching import readable_fields
from .matching import settings as matching_settings
from .neighbours import MOST, closest_in_other_languages
from .responses import InputError, Response
from .screen import MASK, mask, screen, screen_reading, unscreened
from .textutil import without_direction_controls, words

SCHEMA_VERSION = "1.1"
REPRESENTATIVES = 3
KEYWORDS = 5
LABEL_KEYWORDS = 3
LABEL_MIN_SIZE = 3
"""Groups of two get no label from their words until a curator names them."""
EXCERPT_CHARS = 1000
"""Longest text in an excerpt. The default model reads 512 tokens, which is
about 1,900 to 2,500 characters of the synthetic proposals, so a quote stays
well within what it read."""
MMR_BALANCE = 0.5
"""Weight of centrality against difference when picking extra representatives."""
_SCREENED = frozenset(SCREENING)
# Members with these flags are shown as representatives only if nothing else
# is left, and screened members only after the rest.
_NOT_SHOWN = {"duplicate", "field_mismatch", *SCREENING}


@dataclass(frozen=True)
class Options:
    threshold: float | str = "auto"
    centre: bool = True
    rules: FlagRules = field(default_factory=FlagRules)
    dictionary: Dictionary | None = None
    dictionary_signal: bool = False
    batch_size: int = DEFAULT_BATCH_SIZE
    """Texts per model call. The default, 1, encodes each text on its own, so
    adding or removing a proposal never changes another proposal's embedding.
    Larger batches are faster, but each vector then depends slightly on the
    texts in its batch."""


def _counts(langs: Sequence[str]) -> dict[str, int]:
    counter = Counter(langs)
    return dict(sorted(counter.items(), key=lambda item: (-item[1], item[0])))


def _cap(text: str) -> tuple[str, bool]:
    """At most ``EXCERPT_CHARS`` characters, cut at a space, then an ellipsis."""
    if len(text) <= EXCERPT_CHARS:
        return text, False
    cut = text[:EXCERPT_CHARS]
    space = max(cut.rfind(" "), cut.rfind("\n"))
    if space > EXCERPT_CHARS // 2:
        cut = cut[:space]
    return cut.rstrip() + "\u2026", True


def excerpt(
    response: Response, dictionary: Dictionary | None, *, rules: FlagRules | None = None
) -> dict[str, Any]:
    """The author's original words first, with at most one labelled reading aid.

    The aid is the author's own Indonesian text when there is one, otherwise
    word glosses from the dictionary, otherwise nothing. Never a machine
    translation. What the screening rules find is masked (``"masked": true``)
    and each text is cut to ``EXCERPT_CHARS`` characters (``"truncated": true``);
    the full text stays on the wiki page. What they find only in the Latin
    reading of a script cannot be masked in the script, and script they
    cannot read word by word (:func:`benang_merah.screen.unscreened`) can
    hide what they look for, as can a text too long to read in full
    (``Response.cut``), so then the excerpt is ``MASK`` alone, without a
    reading aid. Titles count too, though no excerpt quotes one: the flag for
    what a title holds says that none of the proposal's words are quoted.
    Direction controls are left out.
    """
    rules = rules or FlagRules()
    care = rules.needs_care
    lang = response.original_lang
    if lang is None:
        raise ValueError(f"{response.id} has no text")
    fields = screened_fields(response)
    if response.cut or any(unscreened(text) or screen_reading(text, care) for text in fields):
        withheld: dict[str, Any] = {"response_id": response.id, "lang": lang, "text": MASK}
        if response.url:
            withheld["url"] = response.url
        withheld["masked"] = True
        return withheld
    hidden = shortened = False

    def screened(text: str) -> str:
        nonlocal hidden
        spans = [span for found in screen(text, care).values() for span in found]
        hidden = hidden or bool(spans)
        return without_direction_controls(mask(text, spans) if spans else text)

    def capped(text: str) -> str:
        nonlocal shortened
        text, cut = _cap(text)
        shortened = shortened or cut
        return text

    original = screened(response.original_text)
    out: dict[str, Any] = {"response_id": response.id, "lang": lang, "text": capped(original)}
    if lang != "id":
        if "id" in response.texts:
            gloss = capped(screened(response.texts["id"]))
            out["gloss"] = {"lang": "id", "text": gloss, "source": "author"}
        elif dictionary is not None and lang in dictionary.languages:
            glossed = dictionary.gloss(original, lang)
            if glossed:
                out["gloss"] = {"lang": "id", "text": capped(glossed), "source": "dictionary"}
    if response.url:
        out["url"] = response.url
    shown = [out["text"], out.get("gloss", {}).get("text", "")]
    if hidden and any(MASK in text for text in shown):
        out["masked"] = True
    if shortened:
        out["truncated"] = True
    return out


def dictionary_gloss(response: Response, dictionary: Dictionary | None) -> dict[str, str] | None:
    """The dictionary's word glosses for a proposal, as its excerpt would carry them.

    Only for a proposal that screening found nothing in, since nothing is
    masked here. None when the original is Indonesian, when the author wrote
    an Indonesian version (that is the reading aid then), and when the
    dictionary knows none of its words. Cut like a quote.
    """
    lang = response.original_lang
    if dictionary is None or lang is None or lang == "id" or "id" in response.texts:
        return None
    if lang not in dictionary.languages:
        return None
    glossed = dictionary.gloss(without_direction_controls(response.original_text), lang)
    if not glossed:
        return None
    return {"lang": "id", "text": _cap(glossed)[0], "source": "dictionary"}


def keyword_text(response: Response, dictionary: Dictionary | None) -> tuple[str, str]:
    """Text and language used for keywords: the author's Indonesian where present,
    otherwise the dictionary rendering of a local language proposal, otherwise the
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


def _similarity(value: float) -> float:
    """A cosine similarity as the result records it: within [-1, 1], to three places."""
    return round(min(max(value, -1.0), 1.0), 3) + 0.0  # + 0.0 turns -0.0 into 0.0


def member_details(rows: list[int], sims: np.ndarray, langs: list[str]) -> list[dict[str, Any]]:
    """For each row of a group, its language and its mean similarity to the other rows."""
    inner = sims[np.ix_(rows, rows)]
    others = (inner.sum(axis=1) - np.diag(inner)) / max(len(rows) - 1, 1)
    return [
        {"lang": langs[row], "similarity": _similarity(float(others[position]))}
        for position, row in enumerate(rows)
    ]


def closest_groups(
    alone: list[int], groups: list[list[int]], sims: np.ndarray
) -> dict[int, tuple[int, float]]:
    """For each row in ``alone``, the group whose rows it is most similar to on
    average, as an index into ``groups``, and that mean similarity. The earlier
    group wins a tie. Empty when there are no groups."""
    if not alone or not groups:
        return {}
    share = np.zeros((sims.shape[0], len(groups)))
    for index, rows in enumerate(groups):
        share[rows, index] = 1.0 / len(rows)
    means = sims[alone] @ share
    best = means.argmax(axis=1)
    return {
        row: (int(best[position]), float(means[position, best[position]]))
        for position, row in enumerate(alone)
    }


def asked_words(wikithon: dict[str, Any]) -> frozenset[str]:
    """The question's words, case folded, in every language it is asked in."""
    return frozenset(word for text in wikithon["question"].values() for word in words(text))


def label_keywords(keywords: Sequence[str], size: int, asked: frozenset[str]) -> list[str]:
    """The keywords a group's label is made of.

    The top keywords of a group of three or more, leaving out each keyword made
    only of words of the question: every proposal answers the question, so its
    words do not tell one group from another. A group whose keywords are all
    the question's gets no label until a curator names it."""
    if size < LABEL_MIN_SIZE:
        return []
    return [term for term in keywords if not set(words(term)) <= asked][:LABEL_KEYWORDS]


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
    found_copies = check_duplicates(responses, options.rules)
    flags: dict[str, Flag] = flag_responses(responses, options.rules, copies=found_copies)
    texted = sorted((r for r in responses if not r.is_empty), key=lambda r: r.order)
    # A field the model cannot read would look like any other text of its
    # length, so it is not used. With no field left, a person reads it.
    readable = readable_fields(texted, embedder)
    for response in texted:
        if not readable[response.id]:
            flags.setdefault(response.id, Flag(response.id)).add(
                "unreadable_script",
                "Written in a script the model cannot read, so it is listed on its own.",
            )
    reasons = {rid: set(flag.reasons) for rid, flag in flags.items()}
    screened = {rid for rid, found in reasons.items() if found & _SCREENED}

    # Very short text and filler carry no idea to group by, and unreadable
    # text gives the model nothing to compare: they are listed under unique,
    # with their flags, and never shape a group. A real proposal under a
    # default title is grouped as usual.
    def carries_idea(response: Response) -> bool:
        if reasons.get(response.id, set()) & {"too_short", "unreadable_script"}:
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
        fields=readable,
    )
    # A registry threshold applies to centred vectors only. Each kind of vector
    # has its own floor, measured on it. Copies of one proposal always share a group.
    calibrated = embedder.spec.threshold if centred else None
    floor = embedder.spec.group_floor if centred else embedder.spec.raw_group_floor
    copies = copy_sets([response.id for response in pool], flags)
    grouping = group(vectors, options.threshold, calibrated, floor=floor, copies=copies)
    # Whether as many pairs reach the floor as unrelated sentences would bring.
    # A note on the groups: it changes none of them.
    shares = embedder.spec.chance_shares if centred else embedder.spec.raw_chance_shares
    compared = chance.check(grouping.sims, langs, copies, floor, shares)

    clusters: dict[int, list[int]] = {}
    for row, label in enumerate(grouping.labels):
        clusters.setdefault(int(label), []).append(row)  # rows are earliest first

    # Largest first, but a group in which every member is screened comes after
    # the others, so a burst of spam does not open the page.
    def held_back(rows: list[int]) -> bool:
        return all(pool[row].id in screened for row in rows)

    groups = sorted(
        (rows for rows in clusters.values() if len(rows) > 1),
        key=lambda g: (held_back(g), -len(g), g[0]),
    )
    alone_rows = [rows[0] for rows in clusters.values() if len(rows) == 1]
    alone = [pool[row] for row in alone_rows]
    unique = sorted(alone + left_out, key=lambda r: r.order)

    # Keywords need words that two members use. Screened proposals give no
    # words, a duplicate adds nothing its original has not said, and words
    # that look like names of people or places are left out.
    silent = screened | {rid for rid, found in reasons.items() if "duplicate" in found}

    # Each keyword is in the language that most of the texts using it are in.
    def keyword_input(response: Response) -> tuple[str, str]:
        text, lang = keyword_text(response, dictionary)
        return ("" if response.id in silent else text), lang

    inputs = [[keyword_input(pool[row]) for row in rows] for rows in groups]
    inputs.append([keyword_input(r) for r in unique])
    names = name_like(text for r in texted for text in r.texts.values())
    asked = asked_words(wikithon)
    keywords = class_keywords_with_languages(
        [[text for text, _ in members] for members in inputs],
        [[lang for _, lang in members] for members in inputs],
        top=KEYWORDS,
        exclude=names,
    )

    clean = {
        row for row, response in enumerate(pool) if not reasons.get(response.id, set()) & _NOT_SHOWN
    }
    unscreened = {row for row, response in enumerate(pool) if response.id not in screened}
    out_groups: list[dict[str, Any]] = []
    for number, rows in enumerate(groups, 1):
        centre = vectors[rows].astype(np.float64).mean(axis=0)
        centre /= np.linalg.norm(centre) or 1.0
        cohesion = float(np.mean(vectors[rows] @ centre))
        eligible = next((tier for tier in (clean, unscreened) if tier & set(rows)), set(rows))
        reps = pick_representatives(rows, vectors, grouping.sims, langs, eligible)
        label_lang = _label_language([keyword_text(pool[row], dictionary)[1] for row in rows])
        terms = [term for term, _ in keywords[number - 1]]
        label = label_keywords(terms, len(rows), asked)
        details = member_details(rows, grouping.sims, langs)
        out_groups.append(
            {
                "id": f"g{number}",
                "label": {
                    "text": {label_lang: ", ".join(label)} if label else {},
                    "source": "auto",
                },
                "keywords": terms,
                "keyword_langs": [lang for _, lang in keywords[number - 1]],
                "size": len(rows),
                "languages": _counts([langs[row] for row in rows]),
                "cohesion": round(min(max(cohesion, -1.0), 1.0), 3),
                "borderline": grouping.borderline(rows),
                "representatives": [
                    excerpt(pool[row], dictionary, rules=options.rules) for row in reps
                ],
                "members": [pool[row].id for row in rows],
                "member_details": {
                    pool[row].id: detail for row, detail in zip(rows, details, strict=True)
                },
                "curation": {"status": "auto"},
            }
        )

    # Each unique voice the engine compared points to the group it is closest
    # to on average. With average linkage that is always below the threshold.
    closest = {
        pool[row].id: {"id": f"g{index + 1}", "similarity": _similarity(similarity)}
        for row, (index, similarity) in closest_groups(alone_rows, groups, grouping.sims).items()
    }

    def unique_excerpt(response: Response) -> dict[str, Any]:
        out = excerpt(response, dictionary, rules=options.rules)
        if response.id in closest:
            out["closest_group"] = closest[response.id]
        return out

    # The closest proposals in other languages, on the vectors that were grouped.
    # The floor is measured on centred vectors, so nothing is recorded without
    # centring. A duplicate is no neighbour when the proposal it repeats can be.
    least = embedder.spec.neighbour_floor
    neighbours: dict[str, list[dict[str, Any]]] | None = None
    if least is not None and centred:
        rows_of = {response.id: row for row, response in enumerate(pool)}
        repeats = {
            row
            for row, response in enumerate(pool)
            if response.id in flags and flags[response.id].duplicate_of in rows_of
        }
        found = closest_in_other_languages(grouping.sims, langs, least, hidden=repeats)
        neighbours = {
            pool[row].id: [
                {"response_id": pool[other].id, "lang": langs[other], "similarity": round(sim, 3)}
                for other, sim in picks
            ]
            for row, picks in enumerate(found)
        }

    order = {r.id: r.order for r in responses}
    ordered_flags = sorted(flags.values(), key=lambda f: order[f.response_id])
    grouped = sum(len(rows) for rows in groups)
    stamp = (generated_at or datetime.now(UTC)).astimezone(UTC).replace(microsecond=0)
    settings: dict[str, Any] = {
        "backend": embedder.spec.backend,
        "texts": "mean of every non-empty text field written by the author that the model can read",
        "matching": matching_settings(),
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
        "neighbours": {"most": MOST, "floor": least, "applied": neighbours is not None},
        "chance": chance.settings(shares),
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
    document: dict[str, Any] = {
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
            # Only when the duplicate check stopped at its limit on work.
            **(
                {"responses_unchecked_for_duplicates": found_copies.unchecked}
                if found_copies.unchecked
                else {}
            ),
            "languages": _counts([r.original_lang or "" for r in texted]),
        },
        "chance": compared,
        "groups": out_groups,
        "unique": [unique_excerpt(r) for r in unique],
        "flags": [flag.to_json() for flag in ordered_flags],
    }
    if neighbours is not None:
        document["neighbours"] = neighbours
    if dictionary is not None:
        # A reading aid for every proposal that may be quoted, not only for the
        # ones quoted above. Its headwords repeat the proposal's words in order,
        # so a wiki keeps none of them, as it keeps no excerpt's words.
        document["glosses"] = {
            response.id: aid
            for response in texted
            if response.id not in screened and (aid := dictionary_gloss(response, dictionary))
        }
    # The page and revision each proposal was read from, so that a wiki quotes it
    # only while it still says what was screened here.
    revisions = {
        response.id: {"page_id": response.page_id, "revision_id": response.revision_id}
        for response in responses
        if response.page_id is not None and response.revision_id is not None
    }
    if revisions:
        document["revisions"] = revisions
    return document
