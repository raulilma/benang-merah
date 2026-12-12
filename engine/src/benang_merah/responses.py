"""Read Wikithon responses and the question they answer.

Input is JSON Lines in the format of ``schema/responses.schema.json``. Only
the fields the engine needs are kept. ``meta`` (age band, school and similar
context) is never read into memory past parsing, so it cannot reach any output.

Files are read the way people save them: UTF-8 with or without a byte order
mark, or UTF-16 with one. A problem that would change what someone wrote
stops the run with a message that names the file and line and says what to
do. What the engine can safely repair or leave out (half of a character, a
link that is not a web address, a field it does not read) is reported as a
warning, once per kind.

Each text and title is read up to ``TEXT_LIMIT`` characters. A longer one
is read only that far, and the proposal is flagged for a person to read.
"""

from __future__ import annotations

import codecs
import json
import logging
import re
import unicodedata
import urllib.parse
from collections.abc import Iterator, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from difflib import get_close_matches
from pathlib import Path
from typing import Any

log = logging.getLogger(__name__)

LANG_KEY = re.compile(r"^[a-z]{2,3}(?:-[a-z]{4})?\Z")
"""A language key: two or three lower case letters, optionally followed by a
script of four, written as MediaWiki writes it (``ban-bali`` is Balinese in
Balinese script). There is no region: MediaWiki has no code with a region for
a language of Indonesia."""
NATIONAL = ("id", "en")
SOURCES = ("synthetic", "nusax", "wiki")
FIELDS = ("id", "wikithon", "title", "text", "created", "url", "page_id", "revision_id", "meta")
# Field names as someone might type them in Indonesian, for a hint.
_INDONESIAN_FIELDS = {
    "teks": "text",
    "usulan": "text",
    "jawaban": "text",
    "isi": "text",
    "judul": "title",
}

ALIASES: dict[str, str] = {
    # ISO 639-2 and 639-3 codes of languages that have a two-letter code. NusaX
    # uses ind, eng, jav and sun.
    "ind": "id",
    "eng": "en",
    "jav": "jv",
    "sun": "su",
    "msa": "ms",
    # Withdrawn two-letter codes that some software still writes.
    "in": "id",
    "jw": "jv",
}
"""Language keys read as another key."""

LOCAL_LANGUAGES: frozenset[str] = frozenset(
    {
        # The table in docs/data-format.md, and the other languages of the NusaX corpus.
        *("jv", "su", "mad", "ban", "bjn", "bug", "mak", "sas", "ace", "min", "bbc", "nij"),
        # The other languages that the Unicode CLDR lists for Indonesia.
        *("ms", "bew", "ljp", "rej", "gor", "kge", "aoz", "kvr", "lbw", "gay", "rob", "mdr"),
        *("sxn", "sly", "mwv", "kaw", "zh"),
    }
)
"""Local languages the engine knows. Only these can outrank Indonesian as the
original language of a proposal; other codes are kept but warned about."""

KNOWN_LANGUAGES: frozenset[str] = LOCAL_LANGUAGES | frozenset(NATIONAL)

_SURROGATE = re.compile("[\ud800-\udfff]")
# Characters a web address in a link must not contain as they are: they end or
# change a link in Markdown, HTML or wikitext. Wiki page titles cannot contain them.
_NOT_IN_URL = frozenset('<>[]{}|"\\`^')
_JOINERS = frozenset("\u200c\u200d")  # needed inside some words and emoji

TEXT_LIMIT = 20_000
"""The most characters of each text and title that the engine reads, after
the spaces around them. Screening and the duplicate check take time that
grows with a text's length, so a very long text could hold up a whole round.
The longest proposal of the synthetic Wikithon has 297 characters and the
longest sentence of NusaX 539; a longer one is read up to here and flagged
``too_long`` (``flags.py``), so a person reads it on its page."""


class InputError(ValueError):
    """The input files do not follow the documented format."""


@dataclass(frozen=True)
class Response:
    """One proposal, as written by its author."""

    id: str
    wikithon: str
    text: dict[str, str]
    """The proposal per language, in the order the fields appear in the input."""
    title: dict[str, str] = field(default_factory=dict)
    created: datetime | None = None
    url: str | None = None
    page_id: int | None = None
    """The wiki page it was read from, which a move keeps."""
    revision_id: int | None = None
    """The revision of that page whose words were read."""
    index: int = 0
    """Position in the input file, used to break ties."""
    cut: tuple[str, ...] = ()
    """The fields that were longer than ``TEXT_LIMIT`` characters and were read
    only that far, such as ``text.id``."""

    @property
    def texts(self) -> dict[str, str]:
        """Non-empty text fields, stripped, in input order."""
        return {lang: value.strip() for lang, value in self.text.items() if value.strip()}

    @property
    def is_empty(self) -> bool:
        return not self.texts

    @property
    def original_lang(self) -> str | None:
        """The first non-empty field in a known local language, then Indonesian,
        then English, then any other field.

        This is the rule in docs/data-format.md: when an author writes in a
        local language and also gives their own Indonesian or English version,
        the local language text is taken as the original. A code the engine
        does not know (a typo, or test data such as ``zzz``) never outranks
        Indonesian or English. A key with a script counts as its language, so
        ``ban-bali`` is local as ``ban`` is.
        """
        texts = self.texts
        for lang in texts:
            if language_of(lang) in LOCAL_LANGUAGES:
                return lang
        for national in NATIONAL:
            for lang in texts:
                if language_of(lang) == national:
                    return lang
        return next(iter(texts), None)

    @property
    def original_text(self) -> str:
        lang = self.original_lang
        return self.texts[lang] if lang else ""

    @property
    def order(self) -> tuple[int, datetime, int]:
        """Sort key for "earliest": by creation time when known, then by input order."""
        if self.created is None:
            return (1, datetime.max.replace(tzinfo=UTC), self.index)
        return (0, self.created, self.index)


class _Notes:
    """Warnings about one input file, each said once with the lines it concerns."""

    def __init__(self, path: str | Path) -> None:
        self.path = str(path)
        self.line: int | None = None
        self._seen: dict[tuple[int, str], list[int]] = {}

    def add(self, message: str, level: int = logging.WARNING) -> None:
        lines = self._seen.setdefault((level, message), [])
        if self.line is not None:
            lines.append(self.line)

    def emit(self) -> None:
        for (level, message), lines in self._seen.items():
            if len(lines) == 1:
                log.log(level, "%s:%d: %s", self.path, lines[0], message)
            elif 1 < len(lines) <= 3:
                listed = ", ".join(map(str, lines[:-1])) + f" and {lines[-1]}"
                log.log(level, "%s: %s (lines %s)", self.path, message, listed)
            elif lines:
                log.log(
                    level, "%s: %s (%d lines, first %d)", self.path, message, len(lines), lines[0]
                )
            else:
                log.log(level, "%s: %s", self.path, message)


def read_lines(path: str | Path, encoding: str = "utf-8") -> Iterator[tuple[int, str]]:
    """Number and text of each line of ``path``, without its line end.

    UTF-8 is read with or without a byte order mark, and UTF-16 when the file
    starts with one, as Excel's "Unicode Text" and older Notepad save it.
    ``encoding`` applies to files without a byte order mark; it must store
    plain letters as single bytes, like cp1252. Lines end at ``\\n`` only,
    so a U+2028 inside a JSON string does not split a line.
    """
    with Path(path).open("rb") as handle:
        start = handle.peek(4)[:4]
        if start.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
            try:
                text = handle.read().decode("utf-16")
            except UnicodeDecodeError:
                raise InputError(
                    f"{path}: starts like UTF-16 text but is not; save the file as UTF-8"
                ) from None
            for number, line in enumerate(text.split("\n"), 1):
                yield number, line.removesuffix("\r")
            return
        if start.startswith(codecs.BOM_UTF8):
            handle.read(len(codecs.BOM_UTF8))
            encoding = "utf-8"
        utf8 = codecs.lookup(encoding).name == "utf-8"
        for number, raw in enumerate(handle, 1):
            try:
                line = raw.decode(encoding)
            except UnicodeDecodeError as error:
                byte = f"byte 0x{raw[error.start]:02X} at column {error.start + 1}"
                if not utf8:
                    raise InputError(
                        f"{path}:{number}: this line is not {encoding} text ({byte}); "
                        "check --encoding"
                    ) from None
                raise InputError(
                    f"{path}:{number}: this line is not UTF-8 text ({byte}). Save the file "
                    "as UTF-8, or pass --encoding cp1252 if an older Windows program saved it"
                ) from None
            yield number, line.removesuffix("\n").removesuffix("\r")


def json_problem(error: json.JSONDecodeError, *, lines: bool = False) -> str:
    """What is wrong with a JSON text, in plain words, with the column."""
    message = error.msg
    at_end = error.pos >= len(error.doc.rstrip())
    if message.startswith("Unterminated string") or (at_end and message.startswith("Expecting")):
        hint = "it seems cut off, or has a line break inside a text"
    elif message.startswith("Invalid control character"):
        hint = r"a tab or line break inside a text must be written as \t or \n"
    elif message.startswith("Expecting property name"):
        hint = "a name is not in double quotes, or a comma comes right before }"
    elif message.startswith("Expecting ':'"):
        hint = "a colon is missing after a name"
    elif message.startswith("Expecting ','"):
        hint = "a comma is missing between two values"
    elif message.startswith("Expecting value"):
        hint = "a value is missing or not valid; a text goes in double quotes"
    elif message.startswith("Extra data"):
        hint = "there is more after the end of the object"
        if lines:
            hint += "; put each proposal on a line of its own"
    elif "escape" in message:
        hint = r"a backslash inside a text must be written as \\"
    else:
        hint = message[:1].lower() + message[1:]
    return f"not valid JSON at column {error.colno}: {hint}"


def read_json(path: str | Path, encoding: str = "utf-8") -> Any:
    """The JSON document in ``path``, read like :func:`read_lines`."""
    text = "\n".join(line for _, line in read_lines(path, encoding))
    try:
        return json.loads(text)
    except json.JSONDecodeError as error:
        raise InputError(f"{path}:{error.lineno}: {json_problem(error)}") from None
    except RecursionError:
        raise InputError(f"{path}: nested too deeply to read") from None


def is_web_url(value: str) -> bool:
    """True for a full ``http`` or ``https`` address with nothing that could end a link.

    Spaces, control characters, quotes and the brackets ``<>[]{}`` are not
    allowed as they are; a wiki writes them percent-encoded. Parentheses are,
    since wiki page titles use them.
    """
    if not value or any(
        char in _NOT_IN_URL or unicodedata.category(char)[0] in "CZ" for char in value
    ):
        return False
    try:
        parts = urllib.parse.urlsplit(value)
    except ValueError:
        return False
    return parts.scheme.lower() in ("http", "https") and bool(parts.netloc)


def _did_you_mean(word: str, choices: Sequence[str]) -> str:
    guess = _INDONESIAN_FIELDS.get(word.lower())
    close = [guess] if guess in choices else get_close_matches(word.lower(), choices, 1, 0.6)
    return f" (did you mean {close[0]}?)" if close else ""


def language_of(key: str) -> str:
    """The language a key names, without its script: ``ban`` for ``ban-bali``."""
    return key.partition("-")[0]


def language_key(key: Any, where: str, name: str) -> str:
    """``key`` as the engine stores it (see ``LANG_KEY``), aliases mapped."""
    if isinstance(key, str) and LANG_KEY.match(key):
        language, dash, script = key.partition("-")
        return ALIASES.get(language, language) + dash + script
    hint = ""
    if isinstance(key, str):
        # ban-Bali as BCP 47 writes it, ban_bali, or a region such as id-ID.
        parts = re.split(r"[-_\s]", key.strip().lower())
        language = ALIASES.get(parts[0], parts[0])
        scripts = [part for part in parts[1:2] if re.fullmatch("[a-z]{4}", part)]
        guess = "-".join([language, *scripts])
        if LANG_KEY.match(guess):
            hint = f" (did you mean {guess}?)"
    raise InputError(
        f"{where}: {name} has an invalid language key {key!r}: use two or three "
        "lower case letters, such as id or jv, and for a script four more, as in "
        f"ban-bali{hint}"
    )


def _multitext(
    value: Any,
    where: str,
    name: str,
    notes: _Notes | None = None,
    cut: list[str] | None = None,
) -> dict[str, str]:
    """A text keyed by language. With ``cut``, each text is read up to
    ``TEXT_LIMIT`` characters, and the names of those that were longer are
    added to it."""
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise InputError(
            f'{where}: {name} must be an object keyed by language, such as {{"id": "..."}}'
        )
    out: dict[str, str] = {}
    written: dict[str, str] = {}
    for key, text in value.items():
        lang = language_key(key, where, name)
        if not isinstance(text, str):
            raise InputError(f"{where}: {name}.{key} must be a string")
        if lang in out:
            raise InputError(
                f"{where}: {name} has both {written[lang]!r} and {key!r}, which name the "
                "same language; keep one"
            )
        if _SURROGATE.search(text):
            # A form that cut an emoji in two leaves half of it, which no
            # program can write as UTF-8. U+FFFD marks the spot.
            text = _SURROGATE.sub("\ufffd", text)
            if notes is not None:
                notes.add(
                    "half of a character (often an emoji cut in two) was replaced with U+FFFD"
                )
        if notes is not None:
            if language_of(lang) not in KNOWN_LANGUAGES:
                notes.add(
                    f"language key {lang!r} is not one the engine knows, so it does not "
                    "outrank Indonesian or English as the original language; see "
                    "docs/data-format.md"
                )
            if key != lang:
                notes.add(f"language key {key!r} is read as {lang!r}", logging.INFO)
        if cut is not None and len(text) > TEXT_LIMIT and len(text.strip()) > TEXT_LIMIT:
            text = text.strip()[:TEXT_LIMIT]
            cut.append(f"{name}.{lang}")
            if notes is not None:
                notes.add(
                    f"a text or title longer than {TEXT_LIMIT:,} characters was read only that "
                    "far, and its proposal is flagged too_long for a person to read"
                )
        written[lang] = key
        out[lang] = text
    return out


def _identifier(value: Any, where: str, name: str) -> str:
    """An id or question id: NFC, without surrounding spaces, and plain text."""
    if not isinstance(value, str) or not value:
        raise InputError(f"{where}: {name} must be a non-empty string")
    text = unicodedata.normalize("NFC", value).strip()
    if not text:
        raise InputError(
            f"{where}: {name} is only spaces; give it a name, like the wiki page title"
        )
    for char in text:
        category = unicodedata.category(char)
        if category in ("Cc", "Cs", "Zl", "Zp") or (category == "Cf" and char not in _JOINERS):
            raise InputError(
                f"{where}: {name} has a control or invisible character (U+{ord(char):04X}); "
                "write it as plain text, like the title of the wiki page"
            )
    return text


def _wiki_ids(record: dict[str, Any], where: str) -> tuple[int | None, int | None]:
    """page_id and revision_id, which come together or not at all."""
    ids: list[int | None] = []
    for name in ("page_id", "revision_id"):
        value = record.get(name)
        if value is not None and (
            isinstance(value, bool) or not isinstance(value, int) or value < 1
        ):
            raise InputError(f"{where}: {name} must be a whole number from 1 up")
        ids.append(value)
    if (ids[0] is None) != (ids[1] is None):
        raise InputError(f"{where}: page_id and revision_id come together; give both or neither")
    return ids[0], ids[1]


def _timestamp(value: Any, where: str) -> datetime | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise InputError(f"{where}: created must be an RFC 3339 string")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        raise InputError(f"{where}: created {value!r} is not an RFC 3339 timestamp") from None
    if parsed.tzinfo is None:
        raise InputError(f"{where}: created {value!r} has no time zone offset")
    return parsed.astimezone(UTC)


def _url(value: Any, where: str, notes: _Notes) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise InputError(f"{where}: url must be a string")
    url = value.strip()
    if url and not is_web_url(url):
        notes.add(
            "url is not a web address that starts with http:// or https://, so it was left out"
        )
        return None
    return url or None


def parse_response(record: Any, where: str, index: int, notes: _Notes | None = None) -> Response:
    """One line of responses.jsonl. Warnings go to ``notes``, or are logged at once."""
    if not isinstance(record, dict):
        raise InputError(f"{where}: each line must be one JSON object, {{...}}")
    own = notes is None
    notes = notes if notes is not None else _Notes(where)
    rid = _identifier(record.get("id"), where, "id")
    wikithon = _identifier(record.get("wikithon"), where, "wikithon")
    unknown = [key for key in record if key not in FIELDS]
    if "text" not in record:
        typo = [key for key in unknown if _did_you_mean(key, ["text"])]
        hint = f" (the line has {typo[0]!r}; did you mean text?)" if typo else ""
        raise InputError(f"{where}: text is required{hint}")
    for key in unknown:
        notes.add(f"unknown field {key!r} was left out{_did_you_mean(key, FIELDS)}")
    page_id, revision_id = _wiki_ids(record, where)
    cut: list[str] = []
    response = Response(
        id=rid,
        wikithon=wikithon,
        text=_multitext(record["text"], where, "text", notes, cut),
        title=_multitext(record.get("title"), where, "title", notes, cut),
        created=_timestamp(record.get("created"), where),
        url=_url(record.get("url"), where, notes),
        page_id=page_id,
        revision_id=revision_id,
        index=index,
        cut=tuple(cut),
    )
    if own:
        notes.emit()
    return response


def load_responses(path: str | Path, encoding: str = "utf-8") -> list[Response]:
    """Read a responses.jsonl file. Blank lines are skipped; ids must be unique.

    Ids are compared after normalising, as a wiki would: an id written with a
    decomposed accent is the same id as one written with a composed accent.
    """
    responses: list[Response] = []
    seen: dict[str, tuple[int, str]] = {}
    notes = _Notes(path)
    for number, line in read_lines(path, encoding):
        line = line.removeprefix("\ufeff")  # a file joined from several saved with a BOM
        if not line.strip():
            continue
        where = f"{path}:{number}"
        if line.strip() in ("{", "["):
            raise InputError(
                f"{where}: one whole proposal must be on each line (JSON Lines), not spread "
                "over several lines"
            )
        try:
            record = json.loads(line)
        except json.JSONDecodeError as error:
            raise InputError(f"{where}: {json_problem(error, lines=True)}") from None
        except RecursionError:
            raise InputError(
                f"{where}: nested too deeply to read; a proposal is a flat object like "
                "the example in docs/data-format.md"
            ) from None
        notes.line = number
        response = parse_response(record, where, len(responses), notes)
        written = record["id"]
        if response.id in seen:
            first, earlier = seen[response.id]
            same = "" if earlier == written else " (written differently, but the same id)"
            raise InputError(f"{where}: id {response.id!r} already used on line {first}{same}")
        seen[response.id] = (number, written)
        responses.append(response)
    notes.emit()
    return responses


def check_responses(
    responses: Sequence[Response], wikithon: dict[str, Any], path: str | Path
) -> None:
    """Stop before any slow work when no proposal has text, or they are for another question."""
    if not responses:
        raise InputError(
            f"{path}: no proposals found, the file is empty or has only blank lines; "
            "check that it is the right file"
        )
    if all(r.is_empty for r in responses):
        raise InputError(
            f"{path}: none of the {len(responses)} proposals has any text; each needs "
            'text keyed by language, such as "text": {"id": "..."}'
        )
    wrong = sorted({r.wikithon for r in responses} - {wikithon["id"]})
    if wrong:
        shown = ", ".join(wrong[:3]) + (f" and {len(wrong) - 3} more" if len(wrong) > 3 else "")
        raise InputError(
            f"{path}: the proposals are for {shown}, but the question is {wikithon['id']}; "
            "check that the two files belong together"
        )


def load_wikithon(path: str | Path, encoding: str = "utf-8") -> dict[str, Any]:
    """Read the question as the ``wikithon`` object of the clusters schema."""
    where = str(path)
    data = read_json(path, encoding)
    if not isinstance(data, dict):
        raise InputError(f"{where}: must be one JSON object, {{...}}")
    unknown = sorted(set(data) - {"id", "question", "source", "url"})
    if unknown:
        raise InputError(f"{where}: unknown field(s) {', '.join(unknown)}")
    if "question" not in data:
        raise InputError(f"{where}: question is required")
    notes = _Notes(path)
    wikithon: dict[str, Any] = {
        "id": _identifier(data.get("id"), where, "id"),
        "question": _multitext(data["question"], where, "question", notes),
    }
    if "source" in data:
        if data["source"] not in SOURCES:
            raise InputError(f"{where}: source must be one of {', '.join(SOURCES)}")
        wikithon["source"] = data["source"]
    url = _url(data.get("url"), where, notes)
    if url is not None:
        wikithon["url"] = url
    notes.emit()
    return wikithon
