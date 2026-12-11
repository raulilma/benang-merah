"""A community word list with Indonesian glosses, used as a reading aid.

The file is tab separated, with the header ``headword  lang  gloss_id``. Lines
that start with ``#`` are comments. A headword can be several words ("wong
tuwa"); when headwords overlap, the longest match wins. Cells in double quotes,
as spreadsheets export them, are read without the quotes.

A dictionary gloss is a list of the words it recognised with their Indonesian
meaning, such as ``kepenak: nyaman; ora: tidak``. It is not a translation and
is always labelled as coming from the dictionary.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from pathlib import Path

from .responses import InputError, language_key, read_lines
from .textutil import normalise, words


@dataclass
class Dictionary:
    entries: dict[tuple[str, tuple[str, ...]], str] = field(default_factory=dict)
    """Gloss for each (language, headword words)."""
    sha256: str = ""
    longest: int = 1

    @property
    def languages(self) -> set[str]:
        return {lang for lang, _ in self.entries}

    def add(self, lang: str, headword: str, gloss: str) -> None:
        key = (lang, tuple(words(headword)))
        if key[1] and key not in self.entries:
            self.entries[key] = gloss.strip()
            self.longest = max(self.longest, len(key[1]))

    def _scan(self, text: str, lang: str) -> list[tuple[int, int, str]]:
        """Matches as (first word, word count, gloss), longest match first."""
        tokens = words(text)
        found: list[tuple[int, int, str]] = []
        position = 0
        while position < len(tokens):
            for size in range(min(self.longest, len(tokens) - position), 0, -1):
                gloss = self.entries.get((lang, tuple(tokens[position : position + size])))
                if gloss is not None:
                    found.append((position, size, gloss))
                    position += size
                    break
            else:
                position += 1
        return found

    def gloss(self, text: str, lang: str) -> str | None:
        """Recognised words with their glosses, in order, each listed once."""
        tokens = words(text)
        seen: set[str] = set()
        parts: list[str] = []
        for start, size, gloss in self._scan(text, lang):
            headword = " ".join(tokens[start : start + size])
            if headword not in seen:
                seen.add(headword)
                parts.append(f"{headword}: {gloss}")
        return "; ".join(parts) or None

    def substitute(self, text: str, lang: str) -> str | None:
        """The text with each recognised word replaced by its gloss.

        Used only inside the engine (keywords, and the optional extra signal
        for grouping), never shown as anyone's words. None when no word is
        recognised.
        """
        original = words(text, lower=False)
        matches = {start: (size, gloss) for start, size, gloss in self._scan(text, lang)}
        if not matches:
            return None
        out: list[str] = []
        position = 0
        while position < len(original):
            if position in matches:
                size, gloss = matches[position]
                out.append(gloss)
                position += size
            else:
                out.append(original[position])
                position += 1
        return " ".join(out)


def _cell(text: str) -> str:
    """A cell without spaces around it, and without the quotes a spreadsheet adds."""
    text = text.strip()
    if len(text) >= 2 and text[0] == text[-1] == '"':
        text = text[1:-1].replace('""', '"').strip()
    return text


def _separator_hint(line: str) -> str:
    if "\t" in line:
        return ""
    for name, mark in (("commas", ","), ("semicolons", ";")):
        if mark in line:
            return f"; columns must be separated by tabs, and this line uses {name}"
    return "; columns must be separated by tabs, not spaces"


def load_dictionary(path: str | Path, encoding: str = "utf-8") -> Dictionary:
    raw = Path(path).read_bytes()
    dictionary = Dictionary(sha256=hashlib.sha256(raw).hexdigest())
    header: list[str] | None = None
    for number, line in read_lines(path, encoding):
        if not line.strip() or line.startswith("#"):
            continue
        cells = [_cell(cell) for cell in line.split("\t")]
        if header is None:
            header = [normalise(cell) for cell in cells]
            missing = {"headword", "lang", "gloss_id"} - set(header)
            if missing:
                raise InputError(
                    f"{path}:{number}: header needs {', '.join(sorted(missing))}"
                    + _separator_hint(line)
                )
            continue
        if len(cells) != len(header):
            raise InputError(
                f"{path}:{number}: expected {len(header)} columns separated by tabs, "
                f"found {len(cells)}"
            )
        row = dict(zip(header, cells, strict=True))
        lang = language_key(row["lang"], f"{path}:{number}", "lang")
        if row["headword"] and row["gloss_id"]:
            dictionary.add(lang, row["headword"], row["gloss_id"])
    if header is None:
        raise InputError(f"{path}: no header line")
    return dictionary
