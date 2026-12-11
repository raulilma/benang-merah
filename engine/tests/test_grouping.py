from dataclasses import replace

import numpy as np
import pytest

from benang_merah import grouping
from benang_merah.dictionary import Dictionary
from benang_merah.embed import Embedder
from benang_merah.grouping import (
    CENTRE_PRIOR,
    RENDERING,
    _linkage,
    centre_by_language,
    choose_threshold,
    cut,
    distance_matrix,
    group,
    response_vectors,
    same_grouping,
    silhouette,
    similarity_matrix,
)
from benang_merah.models import MODELS
from benang_merah.responses import Response


class TableEmbedder(Embedder):
    """Looks vectors up in a table, so a test controls the geometry exactly."""

    def __init__(self, table, threshold=None):
        dim = len(next(iter(table.values())))
        self.spec = replace(MODELS["hash"], name="table", dim=dim, threshold=threshold)
        self.table = {text: np.asarray(vector, dtype=np.float32) for text, vector in table.items()}
        self.calls = []

    def _encode(self, texts, batch_size):
        self.calls.append(list(texts))
        return np.stack([self.table[text] for text in texts])


def unit(*rows):
    data = np.asarray(rows, dtype=np.float64)
    return data / np.linalg.norm(data, axis=1, keepdims=True)


def two_languages(per_language, offset):
    """Texts on two topics (axes 0 and 1) in two languages (+offset or -offset on axis 2).

    Returns vectors and languages; topics alternate, so row 0 is topic 0 in
    Javanese, row 1 topic 1 in Javanese and row ``per_language`` topic 0 in
    Indonesian.
    """
    rows, langs = [], []
    for lang, sign in (("jv", 1.0), ("id", -1.0)):
        for i in range(per_language):
            topic = i % 2
            rows.append([1.0 - topic, float(topic), sign * offset])
            langs.append(lang)
    return unit(*rows), langs


def test_centring_removes_a_shared_language_direction():
    vectors, langs = two_languages(2, 3.0)
    raw = vectors @ vectors.T
    assert raw[0, 1] > raw[0, 2]  # before: the same language looks closer than the same topic
    centred = centre_by_language(vectors, langs, prior=0.0)
    sims = centred @ centred.T
    assert sims[0, 2] == pytest.approx(1.0)  # after: one topic in both languages is one point
    assert sims[0, 1] == pytest.approx(-1.0)
    assert np.allclose(np.linalg.norm(centred, axis=1), 1.0)


def test_the_default_prior_keeps_part_of_the_offset_for_small_languages():
    # With 20 texts per language the shrunk mean removes enough of the offset
    # for the topic to win; with 2 texts per language it does not, on purpose.
    vectors, langs = two_languages(20, 2.0)
    sims = centre_by_language(vectors, langs) @ centre_by_language(vectors, langs).T
    assert sims[0, 20] > sims[0, 1]
    vectors, langs = two_languages(2, 2.0)
    sims = centre_by_language(vectors, langs) @ centre_by_language(vectors, langs).T
    assert sims[0, 2] < sims[0, 1]


def test_a_rare_language_is_pulled_towards_the_overall_mean():
    vectors = unit([1, 0, 0], [0, 1, 0], [0, 1, 0], [0, 0, 1])
    langs = ["ban", "id", "id", "id"]
    overall = vectors.mean(axis=0)
    shrunk = (vectors[0] + CENTRE_PRIOR * overall) / (1 + CENTRE_PRIOR)
    expected = (vectors[0] - shrunk) / np.linalg.norm(vectors[0] - shrunk)
    assert np.allclose(centre_by_language(vectors, langs)[0], expected)


def test_a_row_equal_to_its_mean_stays_zero_instead_of_nan():
    centred = centre_by_language(unit([1, 0], [1, 0]), ["id", "id"], prior=0.0)
    assert np.all(np.isfinite(centred))
    assert not centred.any()


def reference_silhouette(distances, labels):
    """The silhouette written the slow, obvious way, with unique voices counting 0."""
    scores = []
    for i, own in enumerate(labels):
        mates = [j for j, label in enumerate(labels) if label == own and j != i]
        if not mates:
            scores.append(0.0)
            continue
        a = np.mean([distances[i, j] for j in mates])
        b = min(
            np.mean([distances[i, j] for j, label in enumerate(labels) if label == other])
            for other in set(labels) - {own}
        )
        scores.append((b - a) / max(a, b))
    return float(np.mean(scores))


def random_units(n, dim, seed):
    vectors = np.random.default_rng(seed).normal(size=(n, dim))
    return vectors / np.linalg.norm(vectors, axis=1, keepdims=True)


def test_silhouette_matches_the_definition():
    distances = distance_matrix(similarity_matrix(random_units(12, 5, seed=7)))
    labels = np.array([1, 1, 1, 2, 2, 3, 3, 3, 3, 4, 5, 2])
    assert silhouette(distances, labels) == pytest.approx(reference_silhouette(distances, labels))


def test_silhouette_is_zero_without_a_real_split():
    distances = distance_matrix(similarity_matrix(unit([1, 0], [0, 1], [1, 1])))
    assert silhouette(distances, np.array([1, 1, 1])) == 0.0
    assert silhouette(distances, np.array([1, 2, 3])) == 0.0


def test_a_pair_exactly_at_the_threshold_stays_together():
    angle = np.arccos(0.8)
    vectors = unit([1, 0], [np.cos(angle), np.sin(angle)])
    assert similarity_matrix(vectors)[0, 1] == pytest.approx(0.8)
    assert list(group(vectors, 0.8, None).labels) == [1, 1]
    assert len(set(group(vectors, 0.81, None).labels)) == 2


def test_average_linkage_merges_on_mean_similarity():
    # a and b are close. c is close to b but far from a, so c joins them only
    # when the mean similarity, (0.3 + 0.8) / 2 = 0.55, reaches the threshold.
    sims = np.array([[1.0, 0.9, 0.3], [0.9, 1.0, 0.8], [0.3, 0.8, 1.0]])
    tree = _linkage(distance_matrix(sims))
    labels = cut(tree, 0.56)
    assert labels[0] == labels[1] != labels[2]
    assert len(set(cut(tree, 0.55))) == 1


def two_tight_groups():
    return unit(
        [1, 0.05, 0], [1, -0.05, 0], [1, 0, 0.05], [0, 1, 0.05], [0, 1, -0.05], [0.05, 1, 0]
    )


def test_auto_threshold_takes_the_middle_of_a_stable_range():
    result = group(two_tight_groups(), "auto", 0.5)
    choice = result.threshold
    assert choice.prior_source == "registry"
    assert choice.candidates == (0.45, 0.55)
    # Every candidate gives the same two groups: one stable range, and its middle.
    assert choice.stable == (0.45, 0.55)
    assert choice.value == 0.5
    assert len(set(result.labels)) == 2
    assert choice.settings() == {
        "mode": "auto",
        "value": 0.5,
        "prior": 0.5,
        "prior_source": "registry",
        "silhouette": round(choice.silhouette, 4),
        "searched": [0.45, 0.55],
        "stable": [0.45, 0.55],
        "floor": None,
    }


def test_auto_threshold_without_calibration_starts_from_a_quantile():
    sims = similarity_matrix(random_units(30, 8, seed=3))
    distances = distance_matrix(sims)
    tree = _linkage(distances)
    choice = choose_threshold(sims, tree, None)
    assert choice.prior_source == "quantile"
    assert choice.prior == pytest.approx(np.quantile(sims[np.triu_indices(30, k=1)], 0.95))
    start = round(choice.prior, 2)
    assert choice.candidates == pytest.approx((start - 0.05, start + 0.05), abs=1e-9)
    low, high = choice.stable
    assert choice.candidates[0] <= low <= choice.value <= high <= choice.candidates[1]
    assert same_grouping(cut(tree, low), cut(tree, high))
    assert choice.silhouette == silhouette(distances, cut(tree, choice.value))


def test_the_prior_only_picks_which_multiples_of_the_step_are_tried():
    # Before #24 the grid moved with the prior, so 0.179 and 0.1828 tried other thresholds.
    vectors = random_units(30, 8, seed=3)
    first, second = group(vectors, "auto", 0.179), group(vectors, "auto", 0.1828)
    assert first.threshold.candidates == second.threshold.candidates == (0.13, 0.23)
    assert first.threshold.value == second.threshold.value
    assert list(first.labels) == list(second.labels)


def four_proposals():
    """a and b always share a group; c and d share one up to a similarity of 0.62."""
    sims = np.full((4, 4), 0.1)
    np.fill_diagonal(sims, 1.0)
    sims[0, 1] = sims[1, 0] = 0.9
    sims[2, 3] = sims[3, 2] = 0.62
    return sims, _linkage(distance_matrix(sims))


@pytest.mark.parametrize(("gain", "expected"), [(0.004, 0.59), (0.006, 0.64)])
def test_a_stricter_range_wins_by_more_than_its_margin(monkeypatch, gain, expected):
    sims, tree = four_proposals()

    def scores(distances, labels):  # c and d apart scores higher by ``gain``
        return 0.3 + (gain if labels[2] != labels[3] else 0.0)

    monkeypatch.setattr(grouping, "silhouette", scores)
    choice = choose_threshold(sims, tree, 0.6)
    assert choice.candidates == (0.55, 0.65)
    # From 0.55 to 0.62, c and d share a group; from 0.63 to 0.65 they do not.
    # A range of eight steps has two middles, and the stricter one is kept.
    assert choice.stable == ((0.55, 0.62) if expected < 0.62 else (0.63, 0.65))
    assert choice.value == expected


@pytest.mark.parametrize(("gain", "expected"), [(0.015, 0.66), (0.03, 0.61)])
def test_a_looser_range_needs_a_wider_margin(monkeypatch, gain, expected):
    sims, tree = four_proposals()

    def scores(distances, labels):  # c and d together scores higher by ``gain``
        return 0.3 + (gain if labels[2] == labels[3] else 0.0)

    monkeypatch.setattr(grouping, "silhouette", scores)
    choice = choose_threshold(sims, tree, 0.64)
    assert choice.candidates == (0.59, 0.69)
    # The start, 0.64, lies where c and d are apart (0.63 to 0.69).
    assert choice.stable == ((0.63, 0.69) if expected > 0.62 else (0.59, 0.62))
    assert choice.value == expected


def test_ties_between_ranges_go_to_the_stricter_one(monkeypatch):
    sims, tree = four_proposals()
    monkeypatch.setattr(grouping, "silhouette", lambda distances, labels: 0.3)
    assert choose_threshold(sims, tree, 0.6).value == 0.59  # the home range, untouched
    monkeypatch.setattr(grouping, "STRICTER_MARGIN", -0.01)
    monkeypatch.setattr(grouping, "LOOSER_MARGIN", -0.01)
    assert choose_threshold(sims, tree, 0.6).value == 0.64


def test_same_grouping_ignores_the_numbers_of_the_labels():
    assert same_grouping(np.array([1, 1, 2]), np.array([5, 5, 3]))
    assert not same_grouping(np.array([1, 1, 2]), np.array([1, 2, 2]))
    assert not same_grouping(np.array([1, 2, 3]), np.array([1, 1, 2]))


def three_proposals(ab, c):
    """a and b at similarity ``ab``; c at similarity ``c`` to both."""
    b = [ab, np.sqrt(1 - ab**2), 0.0]
    y = (c - ab * c) / b[1]
    return unit([1, 0, 0], b, [c, y, np.sqrt(1 - c**2 - y**2)])


def test_borderline_groups_say_whether_they_would_split_or_join():
    found = group(three_proposals(0.805, 0.0), 0.8, None)
    assert found.borderline([0, 1]) == {"split": True, "join": False}
    found = group(three_proposals(0.9, 0.795), 0.8, None)
    assert similarity_matrix(three_proposals(0.9, 0.795))[0, 2] == pytest.approx(0.795)
    assert found.borderline([0, 1]) == {"split": False, "join": True}
    found = group(three_proposals(0.9, 0.5), 0.8, None)
    assert found.borderline([0, 1]) == {"split": False, "join": False}


def test_identical_proposals_share_a_group():
    for copies in (2, 10):
        vectors = unit(*[[0.6, 0.8, 0.0]] * copies)
        found = group(vectors, "auto", None)
        assert len(set(found.labels)) == 1
        # Every pair scores 1, so the start is 0.99, the highest threshold tried.
        assert found.threshold.candidates == (0.94, 0.99)


def test_no_threshold_is_below_the_floor():
    vectors = random_units(30, 8, seed=3)
    assert group(vectors, "auto", 0.18).threshold.candidates == (0.13, 0.23)
    choice = group(vectors, "auto", 0.18, floor=0.3).threshold
    # The start is below the floor: the search starts at the floor and only goes up.
    assert choice.candidates == (0.3, 0.35)
    assert choice.value >= 0.3
    assert choice.settings()["floor"] == 0.3
    assert group(vectors, "auto", 0.32, floor=0.3).threshold.candidates == (0.3, 0.37)
    # The same holds for the start that the data give, the 95th percentile.
    prior = group(vectors, "auto", None).threshold.prior
    assert prior is not None and prior < 0.7
    assert group(vectors, "auto", None, floor=0.7).threshold.candidates == (0.7, 0.75)
    # A fixed threshold below the floor is raised to it, and one above it is kept.
    assert group(vectors, 0.1, None, floor=0.3).threshold.settings() == {
        "mode": "fixed",
        "value": 0.3,
        "floor": 0.3,
    }
    assert group(vectors, 0.5, None, floor=0.3).threshold.value == 0.5


def test_every_group_is_at_least_as_alike_as_the_floor_on_average():
    vectors = random_units(60, 16, seed=7)
    sims = similarity_matrix(vectors)
    for floor in (0.2, 0.3, 0.4):
        labels = group(vectors, "auto", None, floor=floor).labels
        for label in set(labels):
            rows = np.flatnonzero(labels == label)
            if len(rows) > 1:
                pairs = sims[np.ix_(rows, rows)][np.triu_indices(len(rows), k=1)]
                assert pairs.mean() >= floor - 1e-9


def test_unrelated_proposals_form_no_group_above_their_closest_pair():
    # Random directions are as unrelated as proposals get, but the closest
    # 5% of their pairs always shared a group before the floor.
    vectors = random_units(40, 64, seed=5)
    closest = similarity_matrix(vectors)[np.triu_indices(40, k=1)].max()
    assert len(set(group(vectors, "auto", None).labels)) < 40
    assert len(set(group(vectors, "auto", None, floor=closest + 0.01).labels)) == 40


def test_copies_share_a_group_at_every_threshold():
    # Centring 20 or more copies of one text leaves them as zero vectors, alike to nothing.
    vectors = np.zeros((4, 3))
    vectors[3] = [1.0, 0.0, 0.0]
    copies = [[0, 1, 2]]
    assert len(set(group(vectors, "auto", None, floor=0.3).labels)) == 4
    for threshold in ("auto", 0.5, 1.0):
        found = group(vectors, threshold, None, floor=0.3, copies=copies)
        assert len(set(found.labels[:3])) == 1
        assert found.labels[3] != found.labels[0]
        assert len(set(found.stricter[:3])) == 1
        # Representatives and neighbours still see how alike the vectors are.
        assert found.sims[0, 1] == 0.0


def test_fixed_threshold_and_small_inputs():
    vectors = two_tight_groups()
    assert group(vectors, 0.9, None).threshold.settings() == {
        "mode": "fixed",
        "value": 0.9,
        "floor": None,
    }
    with pytest.raises(ValueError, match="between -1 and 1"):
        group(vectors, 1.5, None)
    assert list(group(vectors[:1], "auto", None).labels) == [1]
    assert len(group(vectors[:0], "auto", None).labels) == 0


def response(rid, **text):
    return Response(rid, "w", text)


def test_response_vector_is_the_mean_of_its_texts():
    table = {"jv words": [1, 0, 0], "id words": [0, 1, 0], "other": [0, 0, 1]}
    embedder = TableEmbedder(table)
    responses = [response("a", jv="jv words", id=" id words "), response("b", id="other")]
    vectors = response_vectors(responses, embedder, centre=False)
    assert np.allclose(vectors[0], unit([1, 1, 0])[0])
    assert np.allclose(vectors[1], [0, 0, 1])
    assert embedder.calls == [["jv words", "id words", "other"]]


def test_response_vectors_are_centred_unless_switched_off():
    vectors, langs = two_languages(20, 2.0)
    table = {
        f"{i} {lang}": vector for i, (vector, lang) in enumerate(zip(vectors, langs, strict=True))
    }
    responses = [response(str(i), **{lang: f"{i} {lang}"}) for i, lang in enumerate(langs)]
    raw = response_vectors(responses, TableEmbedder(table), centre=False)
    centred = response_vectors(responses, TableEmbedder(table))
    assert (raw @ raw.T)[0, 20] < (raw @ raw.T)[0, 1]  # raw: language wins
    assert (centred @ centred.T)[0, 20] > (centred @ centred.T)[0, 1]  # centred: topic wins


def test_dictionary_rendering_is_one_more_text_only_when_asked():
    d = Dictionary()
    d.add("jv", "aku", "saya")
    table = {"aku": [1, 0], "saya": [0, 1]}
    responses = [response("a", jv="aku")]
    plain = TableEmbedder(table)
    response_vectors(responses, plain, centre=False, dictionary=d)
    assert plain.calls == [["aku"]]
    signal = TableEmbedder(table)
    vectors = response_vectors(
        responses, signal, centre=False, dictionary=d, dictionary_signal=True
    )
    assert signal.calls == [["aku", "saya"]]
    assert np.allclose(vectors[0], unit([1, 1])[0])


def test_dictionary_renderings_are_centred_as_their_own_language(monkeypatch):
    """Counted as Indonesian, renderings outnumber real Indonesian and drag its mean."""
    seen = []
    original = grouping.centre_by_language

    def spy(vectors, langs, prior=CENTRE_PRIOR):
        seen.append(list(langs))
        return original(vectors, langs, prior)

    monkeypatch.setattr(grouping, "centre_by_language", spy)
    d = Dictionary()
    d.add("jv", "aku", "saya")
    table = {"aku": [1, 0], "saya": [0, 1], "Saya juga": [1, 1]}
    responses = [response("a", jv="aku"), response("b", id="Saya juga")]
    response_vectors(responses, TableEmbedder(table), dictionary=d, dictionary_signal=True)
    assert seen == [["jv", RENDERING, "id"]]
    assert RENDERING != "id"


def test_a_response_without_text_cannot_be_embedded():
    with pytest.raises(ValueError, match="no text"):
        response_vectors([response("a", id="  ")], TableEmbedder({"x": [1.0]}))
