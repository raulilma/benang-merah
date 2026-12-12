"""The duplicate check chooses the pairs it compares (#210): it finds exactly what
comparing every pair found, with work that grows with the near copies, and it
stops at a limit on its work, which the result reports."""

import csv
import logging
import random
from collections import Counter
from datetime import UTC, datetime, timedelta
from difflib import SequenceMatcher

import pytest
from conftest import FIXED_TIME, REPO, SYNTHETIC

from benang_merah import duplicates
from benang_merah.cli import main
from benang_merah.duplicates import Duplicates, find
from benang_merah.embed import load_embedder
from benang_merah.flags import DUPLICATE_WORDS, FlagRules, check_duplicates, flag_responses
from benang_merah.pipeline import build_document
from benang_merah.report import render
from benang_merah.responses import Response, load_responses, load_wikithon
from benang_merah.textutil import words

NUSAX = REPO / "eval" / "data" / "nusax"
SIMILARITIES = (0.9, 0.8, 0.95, 1.0, 0.6, 0.3)


def every_pair(responses, similarity):
    """The check as it was before #210: each proposal with text against every
    earlier one in its language, the earliest that its words nearly repeat."""
    ordered = sorted((r for r in responses if not r.is_empty), key=lambda r: r.order)
    tokens = {r.id: words(r.original_text) for r in ordered}
    found = {}
    for position, response in enumerate(ordered):
        mine = tokens[response.id]
        matcher = SequenceMatcher(None, autojunk=False)
        matcher.set_seq2(mine[:DUPLICATE_WORDS])
        for earlier in ordered[:position]:
            theirs = tokens[earlier.id]
            if earlier.original_lang != response.original_lang or not mine or not theirs:
                continue
            shorter, longer = sorted((len(mine), len(theirs)))
            if 2 * shorter / (shorter + longer) < similarity:
                continue
            matcher.set_seq1(theirs[:DUPLICATE_WORDS])
            if matcher.quick_ratio() >= similarity and matcher.ratio() >= similarity:
                found[response.id] = earlier.id
                break
    return found


def same_as_every_pair(responses, similarity):
    found = find(responses, similarity, words=DUPLICATE_WORDS)
    assert found.unchecked == 0
    assert found.of == every_pair(responses, similarity)
    return found


@pytest.mark.parametrize("similarity", [0.9, 0.8, 0.5, 1.0])
@pytest.mark.parametrize(
    "path",
    [
        SYNTHETIC / "responses.jsonl",
        SYNTHETIC / "responses.unrelated.jsonl",
        REPO / "docs" / "examples" / "responses.jsonl",
    ],
    ids=["synthetic", "unrelated", "example"],
)
def test_every_input_in_the_repository_gets_the_same_flags(path, similarity):
    found = same_as_every_pair(load_responses(path), similarity)
    if path.parent == SYNTHETIC and path.name == "responses.jsonl" and similarity == 0.9:
        assert len(found.of) == 2  # the two duplicates the dataset notes list


def nusax(split):
    """Each sentence of a NusaX split, in each of its twelve languages, as a proposal."""
    with (NUSAX / f"{split}.csv").open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    langs = [lang for lang in rows[0] if lang]
    return [
        Response(f"{split}:{row['']}:{lang}", "w", {lang: row[lang]}, index=index)
        for index, (row, lang) in enumerate((row, lang) for row in rows for lang in langs)
    ]


@pytest.mark.parametrize("similarity", [0.9, 0.8])
def test_nusax_gets_the_same_flags(similarity):
    # The validation split, 100 sentences in 12 languages. The test split,
    # 400 more in each, gives the same flags too, but comparing every pair of
    # it takes half a minute.
    responses = nusax("valid")
    assert len(responses) == 1200
    same_as_every_pair(responses, similarity)


def edited(rng, tokens, vocabulary, edits):
    """``tokens`` with ``edits`` words deleted, added, changed, or moved in a block."""
    tokens = list(tokens)
    for _ in range(edits):
        kind = rng.random()
        if kind < 0.3 and tokens:
            del tokens[rng.randrange(len(tokens))]
        elif kind < 0.6:
            tokens.insert(rng.randrange(len(tokens) + 1), rng.choice(vocabulary))
        elif kind < 0.85 and tokens:
            tokens[rng.randrange(len(tokens))] = rng.choice(vocabulary)
        elif len(tokens) > 4:
            start, end = sorted(rng.randrange(len(tokens)) for _ in range(2))
            block = tokens[start:end]
            del tokens[start:end]
            at = rng.randrange(len(tokens) + 1)
            tokens[at:at] = block
    return tokens


def random_set(seed, count=120):
    """Proposals of 1 to 200 words, a few of about a thousand, from a small or a
    large vocabulary, half of them edits of an earlier one, in one to three
    languages, some without words, with ties in time and in input order."""
    rng = random.Random(seed)
    letters = [a + b for a in "bcdfghjklmnprstw" for b in "aiueo"]
    vocabulary = [a + b for a in letters for b in letters][: rng.choice([3, 8, 30, 300])]
    langs = rng.choice([["id"], ["id", "jv"], ["id", "jv", "en"]])
    start = datetime(2026, 11, 1, tzinfo=UTC)
    texts, out = [], []
    for number in range(count):
        if texts and rng.random() < 0.5:
            source = rng.choice(texts)
            tenth, fifth = len(source) // 10 + 1, len(source) // 5 + 1
            edits = rng.choice([0, 0, 1, 1, 2, 3, 5, 8, tenth, fifth])
            tokens = edited(rng, source, vocabulary, edits)
        else:
            length = rng.choice([1, 2, 3, 4, 5, 6, 8, 10, 12, 15, 20, 30, 45, 60, 100, 200])
            if rng.random() < 0.02:
                length = rng.choice([990, 1000, 1010, 1200])
            tokens = [rng.choice(vocabulary) for _ in range(length)]
        texts.append(tokens)
        text = "123 456" if rng.random() < 0.05 else " ".join(tokens)
        created = start + timedelta(minutes=rng.randrange(count // 2 + 1))
        out.append(
            Response(
                f"r{number:03}",
                "w",
                {rng.choice(langs): text},
                created=None if rng.random() < 0.3 else created,
                index=rng.randrange(3),
            )
        )
    rng.shuffle(out)
    return out


@pytest.mark.parametrize("seed", range(24))
def test_random_sets_get_the_same_flags(seed):
    responses = random_set(seed)
    for similarity in SIMILARITIES:
        same_as_every_pair(responses, similarity)


def test_copies_repeat_what_the_first_copy_repeats():
    text = "sekolah perlu ruang konseling yang aman dan nyaman bagi semua siswa di sini"
    near = text.replace("bagi", "untuk")
    responses = [
        Response(rid, "w", {"id": body}, index=index)
        for index, (rid, body) in enumerate(
            [("a", near), ("b", text), ("c", text), ("d", text), ("e", "lain sama sekali")]
        )
    ]
    for similarity in SIMILARITIES:
        assert same_as_every_pair(responses, similarity).of == every_pair(responses, similarity)
    assert find(responses, 0.9, words=DUPLICATE_WORDS).of == {"b": "a", "c": "a", "d": "a"}
    assert find(responses, 1.0, words=DUPLICATE_WORDS).of == {"c": "b", "d": "b"}


def test_the_count_of_matched_words_is_difflibs():
    rng = random.Random(7)
    for _ in range(300):
        size = rng.choice([2, 3, 6, 40])
        first = [rng.randrange(size) for _ in range(rng.randrange(0, 120))]
        second = [rng.randrange(size) for _ in range(rng.randrange(0, 120))]
        matcher = SequenceMatcher(None, first, second, autojunk=False)
        expected = matcher.ratio()
        budget = duplicates._Budget(10**12)
        counts = Counter(second)
        assert duplicates._ratio(matcher, first, second, counts, budget) == expected


def shuffled(count, size=1000, seed=7):
    """The shape of the security review: long proposals in one language that use
    the same words, from the synthetic proposals, each in another order."""
    bag = [
        word
        for response in load_responses(SYNTHETIC / "responses.jsonl")
        for word in response.text.get("id", "").split()
    ][:size]
    assert len(bag) == size
    rng = random.Random(seed)
    out = []
    for number in range(count):
        rng.shuffle(bag)
        out.append(Response(f"acak_{number:04}", "w", {"id": " ".join(bag)}, index=number))
    return out


def test_long_texts_of_the_same_words_are_not_compared_pair_by_pair():
    # Comparing every pair of these 200 compares 19,900 pairs word for word,
    # each a few milliseconds and some million turns of difflib's loop.
    found = find(shuffled(200), 0.9, words=DUPLICATE_WORDS)
    assert found.of == {}
    assert found.unchecked == 0
    assert found.steps < 5_000_000


def few_words(count, size=150, seed=3):
    """Proposals of three words over and over, each in another order: the
    costliest texts for difflib, and they share their runs of words."""
    rng = random.Random(seed)
    bag = [("ba", "di", "ku")[number % 3] for number in range(size)]
    out = []
    for number in range(count):
        rng.shuffle(bag)
        out.append(Response(f"sedikit_{number:03}", "w", {"id": " ".join(bag)}, index=number))
    return out


def test_the_check_stops_at_its_limit_and_counts_what_it_left():
    responses = few_words(20)
    everything = find(responses, 0.9, words=DUPLICATE_WORDS)
    assert everything.of == every_pair(responses, 0.9)
    work = everything.steps // 3
    found = find(responses, 0.9, words=DUPLICATE_WORDS, work=work)
    assert 0 < found.unchecked < len(responses)
    # Each piece of work is counted before it starts, so the check stops
    # within one call of difflib's matcher past the limit, at most a step for
    # each pair of words of the two texts, and two for each word of one.
    assert work < found.steps <= work + 150 * 150 + 2 * 150
    # What it found before it stopped is what comparing every pair finds.
    assert found.of == every_pair(responses[: len(responses) - found.unchecked], 0.9)


def test_a_check_that_stops_still_flags_what_it_found():
    responses = [*few_words(20), Response("late", "w", {"id": "satu dua tiga empat"}, index=99)]
    copies = check_duplicates(responses, FlagRules(), work=200_000)
    assert copies.unchecked > 0
    flags = flag_responses(responses, FlagRules(), copies=copies)
    assert {rid for rid, flag in flags.items() if "duplicate" in flag.reasons} == set(copies.of)
    given = flag_responses(responses, FlagRules(), copies=Duplicates({"late": "x"}))
    assert given["late"].duplicate_of == "x"


@pytest.fixture
def limited(monkeypatch):
    """A limit low enough that the synthetic Wikithon reaches it."""
    monkeypatch.setattr(duplicates, "WORK", 2_000)


def test_the_result_says_how_many_proposals_the_check_did_not_reach(
    limited, clusters_validator, accounting
):
    responses = load_responses(SYNTHETIC / "responses.jsonl")
    wikithon = load_wikithon(SYNTHETIC / "wikithon.json")
    doc = build_document(responses, wikithon, load_embedder("hash"), generated_at=FIXED_TIME)
    unchecked = doc["summary"]["responses_unchecked_for_duplicates"]
    with_words = sum(1 for r in responses if words(r.original_text))
    assert 0 < unchecked <= with_words
    assert [error.message for error in clusters_validator.iter_errors(doc)] == []
    assert accounting(doc) == []
    assert list(doc["summary"]) == [
        "responses_total",
        "responses_grouped",
        "responses_unique",
        "responses_flagged",
        "responses_unchecked_for_duplicates",
        "languages",
    ]
    report = render(doc, "en")
    assert f"Proposals it did not check: {unchecked}." in report
    assert report.index("Proposals it did not check") > report.index("## Need a look")
    assert f"Usulan yang belum diperiksa: {unchecked}." in render(doc, "id")


def test_a_result_that_compared_every_proposal_says_nothing_of_it(accounting):
    responses = load_responses(SYNTHETIC / "responses.jsonl")
    wikithon = load_wikithon(SYNTHETIC / "wikithon.json")
    doc = build_document(responses, wikithon, load_embedder("hash"), generated_at=FIXED_TIME)
    assert "responses_unchecked_for_duplicates" not in doc["summary"]
    assert "did not check" not in render(doc, "en")
    placed = doc["summary"]["responses_grouped"] + doc["summary"]["responses_unique"]
    broken = {**doc, "summary": {**doc["summary"], "responses_unchecked_for_duplicates": 999}}
    assert accounting(broken) == [
        f"the duplicate check left 999 proposals unchecked, but the result places {placed}"
    ]


def test_the_run_warns_when_the_check_stops(limited, tmp_path, caplog):
    out = tmp_path / "out.json"
    args = ["group", str(SYNTHETIC / "responses.jsonl"), "--wikithon"]
    assert main([*args, str(SYNTHETIC / "wikithon.json"), "--model", "hash", "-o", str(out)]) == 0
    assert "the duplicate check stopped at its limit on work" in caplog.text
    assert any(record.levelno == logging.WARNING for record in caplog.records)
