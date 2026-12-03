"""Read Wikithon responses and the question they answer.

Input is JSON Lines in the format of ``schema/responses.schema.json``. Only
the fields the engine needs are kept. ``meta`` (age band, school and similar
context) is never read into memory past parsing, so it cannot reach any output.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

LANG_KEY = re.compile(r"^[a-z]{2,3}$")
NATIONAL = ("id", "en")
SOURCES = ("synthetic", "nusax", "wiki")


class InputError(ValueError):
    """The input files do not follow the documented format."""


@dataclass(frozen=True)
class Response:
    """One answer, as written by its author."""

    id: str
    wikithon: str
    text: dict[str, str]
    """Answer per language, in the order the fields appear in the input."""
    title: dict[str, str] = field(default_factory=dict)
    created: datetime | None = None
    url: str | None = None
    index: int = 0
    """Position in the input file, used to break ties."""

    @property
    def texts(self) -> dict[str, str]:
        """Non-empty answer fields, stripped, in input order."""
        return {lang: value.strip() for lang, value in self.text.items() if value.strip()}

    @property
    def is_empty(self) -> bool:
        return not self.texts

    @property
    def original_lang(self) -> str | None:
        """The first non-empty local language field, then Indonesian, then English.

        This is the rule in docs/data-format.md: when an author writes in a
        local language and also gives their own Indonesian or English version,
        the local language text is taken as the original.
        """
        texts = self.texts
        for lang in texts:
            if lang not in NATIONAL:
                return lang
        for lang in NATIONAL:
            if lang in texts:
                return lang
        return None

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


def _multitext(value: Any, where: str, name: str) -> dict[str, str]:
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise InputError(f"{where}: {name} must be an object keyed by language")
    for key, text in value.items():
        if not isinstance(key, str) or not LANG_KEY.match(key):
            raise InputError(f"{where}: {name} has an invalid language key {key!r}")
        if not isinstance(text, str):
            raise InputError(f"{where}: {name}.{key} must be a string")
    return dict(value)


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


def parse_response(record: Any, where: str, index: int) -> Response:
    if not isinstance(record, dict):
        raise InputError(f"{where}: each line must be a JSON object")
    for key in ("id", "wikithon"):
        if not isinstance(record.get(key), str) or not record[key]:
            raise InputError(f"{where}: {key} must be a non-empty string")
    if "text" not in record:
        raise InputError(f"{where}: text is required")
    url = record.get("url")
    if url is not None and not isinstance(url, str):
        raise InputError(f"{where}: url must be a string")
    return Response(
        id=record["id"],
        wikithon=record["wikithon"],
        text=_multitext(record["text"], where, "text"),
        title=_multitext(record.get("title"), where, "title"),
        created=_timestamp(record.get("created"), where),
        url=url,
        index=index,
    )


def load_responses(path: str | Path) -> list[Response]:
    """Read a responses.jsonl file. Blank lines are skipped; ids must be unique."""
    responses: list[Response] = []
    seen: dict[str, int] = {}
    with Path(path).open(encoding="utf-8") as handle:
        for number, line in enumerate(handle, 1):
            if not line.strip():
                continue
            where = f"{path}:{number}"
            try:
                record = json.loads(line)
            except json.JSONDecodeError as error:
                raise InputError(f"{where}: not valid JSON ({error.msg})") from None
            response = parse_response(record, where, len(responses))
            if response.id in seen:
                raise InputError(
                    f"{where}: id {response.id!r} already used on line {seen[response.id]}"
                )
            seen[response.id] = number
            responses.append(response)
    return responses


def load_wikithon(path: str | Path) -> dict[str, Any]:
    """Read the question as the ``wikithon`` object of the clusters schema."""
    where = str(path)
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise InputError(f"{where}: not valid JSON ({error.msg})") from None
    if not isinstance(data, dict):
        raise InputError(f"{where}: must be a JSON object")
    unknown = sorted(set(data) - {"id", "question", "source", "url"})
    if unknown:
        raise InputError(f"{where}: unknown field(s) {', '.join(unknown)}")
    if not isinstance(data.get("id"), str) or not data["id"]:
        raise InputError(f"{where}: id must be a non-empty string")
    wikithon: dict[str, Any] = {
        "id": data["id"],
        "question": _multitext(data.get("question"), where, "question"),
    }
    if "question" not in data:
        raise InputError(f"{where}: question is required")
    if "source" in data:
        if data["source"] not in SOURCES:
            raise InputError(f"{where}: source must be one of {', '.join(SOURCES)}")
        wikithon["source"] = data["source"]
    if "url" in data:
        if not isinstance(data["url"], str):
            raise InputError(f"{where}: url must be a string")
        wikithon["url"] = data["url"]
    return wikithon
