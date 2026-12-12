"""The schemas' patterns end where the string ends, in every regex engine.

JSON Schema reads a pattern as ECMA 262, where $ matches only at the end of the
string. tools/validate_json.py reads the schemas with Python's re, and the
MediaWiki extension with PHP's PCRE, where a bare $ also matches just before a
final line feed. So each pattern ends in $(?![\\s\\S]), and both validators
refuse a key such as "id\\n", as the engine does.
"""

import copy
import importlib.util
import json
import re
from collections.abc import Callable, Iterator
from types import ModuleType
from typing import Any

import pytest
from conftest import REPO

from benang_merah.responses import LANG_KEY

# A language code, with a script as MediaWiki writes it (ban-bali) and no region.
LANG = "^[a-z]{2,3}(-[a-z]{4})?$(?![\\s\\S])"
# Values each pattern in the schemas must accept, and values it must refuse.
ACCEPT = {
    LANG: ["id", "jv", "ace", "ban", "ban-bali", "ms-arab", "bbc-latn"],
    "^g[0-9]+$(?![\\s\\S])": ["g1", "g12", "g0"],
    "^(g[0-9]+|unique)$(?![\\s\\S])": ["g1", "g12", "unique"],
}
REFUSE = {
    LANG: [
        *("", "i", "abcd", "ID", "id-ID", " id", "id "),
        *("ban-Bali", "ban_bali", "ban-bal", "ban-balii", "en-gb", "ban-", "-bali", "ban-bali-x"),
    ],
    "^g[0-9]+$(?![\\s\\S])": ["", "g", "G1", "g1a", "1", "g\u0661"],
    "^(g[0-9]+|unique)$(?![\\s\\S])": ["", "g", "Unique", "uniques", "g1unique", "unique "],
}
# Characters that some regex engine takes for the end of a line.
LINE_ENDS = ["\n", "\n\n", "\r\n", "\r", "\x0b", "\x0c", "\x85", "\u2028", "\u2029", "\x00"]


def patterns(node: Any, where: str = "#") -> Iterator[tuple[str, str]]:
    """Every pattern in a schema, with where it is."""
    if isinstance(node, dict):
        for key, value in node.items():
            if key == "pattern" and isinstance(value, str):
                yield where, value
            elif key == "patternProperties":
                yield from ((f"{where}/{key}", pattern) for pattern in value)
            else:
                yield from patterns(value, f"{where}/{key}")
    elif isinstance(node, list):
        for index, value in enumerate(node):
            yield from patterns(value, f"{where}/{index}")


@pytest.fixture(scope="module")
def validate_json() -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "validate_json", REPO / "tools" / "validate_json.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize("name", ["clusters", "responses"])
def test_every_pattern_ends_where_the_string_ends(name):
    schema = json.loads((REPO / "schema" / f"{name}.schema.json").read_text(encoding="utf-8"))
    found = list(patterns(schema))
    assert found
    for where, pattern in found:
        assert pattern in ACCEPT, f"{where}: add values for {pattern!r} to ACCEPT and REFUSE"
        for value in ACCEPT[pattern]:
            assert re.search(pattern, value), (where, value)
            for end in LINE_ENDS:
                assert not re.search(pattern, value + end), (where, value + end)
                assert not re.search(pattern, end + value), (where, end + value)
        for value in REFUSE[pattern]:
            assert not re.search(pattern, value), (where, value)


def test_the_engine_takes_the_language_keys_the_schemas_take():
    values = [*ACCEPT[LANG], *REFUSE[LANG]]
    for value in [*values, *(value + end for value in ACCEPT[LANG] for end in LINE_ENDS)]:
        assert bool(LANG_KEY.match(value)) == bool(re.search(LANG, value)), value


def rename(mapping: dict[str, Any], key: str, new: str) -> None:
    mapping[new] = mapping.pop(key)


def test_the_repository_tool_refuses_a_language_key_that_ends_in_a_line_feed(validate_json):
    validator = validate_json.load_validator("responses.schema.json")
    record = {
        "id": "WikithonResponse:Uji_01",
        "wikithon": "Wikithon:Uji",
        "title": {"jv": "Judul"},
        "text": {"jv": "Teks sintetis", "id": "Teks sintetis"},
    }
    assert list(validator.iter_errors(record)) == []
    for field in ("title", "text"):
        broken = copy.deepcopy(record)
        rename(broken[field], "jv", "jv\n")
        assert [e.json_path for e in validator.iter_errors(broken)] == [f"$.{field}"]


# One place for each pattern in the clusters schema, broken in the example result.
CLUSTERS: dict[str, tuple[Callable[[dict[str, Any]], None], str]] = {
    "a language key in the question": (
        lambda d: rename(d["wikithon"]["question"], "id", "id\n"),
        "$.wikithon.question",
    ),
    "a language key in the summary": (
        lambda d: rename(d["summary"]["languages"], "jv", "jv\n"),
        "$.summary.languages",
    ),
    "a language key in a label": (
        lambda d: rename(d["groups"][0]["label"]["text"], "id", "id\n"),
        "$.groups[0].label.text",
    ),
    "a language key in a group's counts": (
        lambda d: rename(d["groups"][0]["languages"], "jv", "jv\n"),
        "$.groups[0].languages",
    ),
    "the language of a quote": (
        lambda d: d["groups"][0]["representatives"][0].update(lang="jv\n"),
        "$.groups[0].representatives[0].lang",
    ),
    "a group id": (
        lambda d: d["groups"][0].update(id="g1\n"),
        "$.groups[0].id",
    ),
    "the group a group was merged into": (
        lambda d: d["groups"][0]["curation"].update(merged_into="g2\n"),
        "$.groups[0].curation.merged_into",
    ),
}


@pytest.mark.parametrize("name", CLUSTERS)
def test_the_repository_tool_refuses_a_line_feed_after_a_key_or_an_id(validate_json, name):
    validator = validate_json.load_validator("clusters.schema.json")
    doc = json.loads((REPO / "docs" / "examples" / "clusters.json").read_text(encoding="utf-8"))
    assert list(validator.iter_errors(doc)) == []
    brk, path = CLUSTERS[name]
    brk(doc)
    assert [e.json_path for e in validator.iter_errors(doc)] == [path]
