"""Load the NusaX machine translation splits copied under eval/data/nusax.

The sentiment label of each test sentence is also read, from the NusaX
sentiment data, for the stress test in stress.py.

Every file is checked against SHA256SUMS before it is read, so a result can only
come from the exact upstream files named in eval/data/nusax/README.md.
"""

from __future__ import annotations

import csv
import hashlib
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from benang_merah_eval.paths import DATA_DIR

NUSAX_REPOSITORY = "https://github.com/IndoNLP/nusax"
NUSAX_COMMIT = "75b0be5d982348332509f296e10d9bf9cb66d60f"
NUSAX_PAPER = "https://aclanthology.org/2023.eacl-main.57/"
NUSAX_LICENCE = "CC BY-SA 4.0"
NUSAX_LICENCE_URL = "https://creativecommons.org/licenses/by-sa/4.0/"
NUSAX_CITATION = (
    "Winata, G. I., Aji, A. F., Cahyawijaya, S., Mahendra, R., Koto, F., Romadhony, A., "
    "Kurniawan, K., Moeljadi, D., Prasojo, R. E., Fung, P., Baldwin, T., Lau, J. H., "
    "Sennrich, R. and Ruder, S. (2023). "
    "NusaX: Multilingual Parallel Sentiment Dataset for 10 Indonesian Local Languages. "
    "Proceedings of EACL 2023, pages 815 to 834."
)

# NusaX column name to BCP 47 primary subtag, as in docs/data-format.md.
NUSAX_COLUMNS: dict[str, str] = {
    "indonesian": "id",
    "english": "en",
    "javanese": "jv",
    "sundanese": "su",
    "acehnese": "ace",
    "balinese": "ban",
    "banjarese": "bjn",
    "buginese": "bug",
    "madurese": "mad",
    "minangkabau": "min",
    "ngaju": "nij",
    "toba_batak": "bbc",
}

PIVOT = "id"
# The local languages named in the evaluation question, compared with Indonesian.
FOCUS: tuple[str, ...] = ("ban", "bjn", "bug", "jv", "mad")
OTHER_LOCAL: tuple[str, ...] = ("ace", "bbc", "min", "nij", "su")
# Display order: Indonesian, the focus languages, the other local languages, English.
LANGUAGES: tuple[str, ...] = (PIVOT, *FOCUS, *OTHER_LOCAL, "en")
LOCAL: tuple[str, ...] = (*FOCUS, *OTHER_LOCAL)
# Language mixes that experiments are run on: the question's languages, and every NusaX language.
SETTINGS: dict[str, tuple[str, ...]] = {"focus": (PIVOT, *FOCUS), "all": LANGUAGES}

# Names for people: Indonesian first, then English.
LANGUAGE_NAMES: dict[str, dict[str, str]] = {
    "id": {"id": "Bahasa Indonesia", "en": "Indonesian"},
    "ban": {"id": "Bahasa Bali", "en": "Balinese"},
    "bjn": {"id": "Bahasa Banjar", "en": "Banjar"},
    "bug": {"id": "Bahasa Bugis", "en": "Buginese"},
    "jv": {"id": "Bahasa Jawa", "en": "Javanese"},
    "mad": {"id": "Bahasa Madura", "en": "Madurese"},
    "ace": {"id": "Bahasa Aceh", "en": "Acehnese"},
    "bbc": {"id": "Bahasa Batak Toba", "en": "Toba Batak"},
    "min": {"id": "Bahasa Minangkabau", "en": "Minangkabau"},
    "nij": {"id": "Bahasa Ngaju", "en": "Ngaju"},
    "su": {"id": "Bahasa Sunda", "en": "Sundanese"},
    "en": {"id": "Bahasa Inggris", "en": "English"},
}


class ChecksumError(RuntimeError):
    """A data file does not match the checksum recorded in SHA256SUMS."""


@dataclass(frozen=True)
class Split:
    """One NusaX split: the same sentences, aligned by id, in every language."""

    name: str
    ids: tuple[str, ...]
    texts: Mapping[str, tuple[str, ...]]

    def __len__(self) -> int:
        return len(self.ids)

    @property
    def languages(self) -> tuple[str, ...]:
        return tuple(lang for lang in LANGUAGES if lang in self.texts)


def recorded_checksums(data_dir: Path = DATA_DIR) -> dict[str, str]:
    sums: dict[str, str] = {}
    for line in (data_dir / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
        if line.strip():
            digest, name = line.split(maxsplit=1)
            sums[name.strip()] = digest
    return sums


def sha256_of(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify(path: Path, data_dir: Path = DATA_DIR) -> None:
    name = path.relative_to(data_dir).as_posix()
    expected = recorded_checksums(data_dir).get(name)
    if expected is None:
        raise ChecksumError(f"{name} is not listed in SHA256SUMS")
    actual = sha256_of(path)
    if actual != expected:
        raise ChecksumError(f"{name}: expected sha256 {expected}, found {actual}")


def load_split(name: str, data_dir: Path = DATA_DIR) -> Split:
    """Load test or valid, with surrounding whitespace removed from each sentence."""
    path = data_dir / f"{name}.csv"
    verify(path, data_dir)
    with path.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.reader(handle))
    header, body = rows[0], rows[1:]
    if header[0] != "":
        raise ValueError(f"{path.name}: expected an unnamed id column first, found {header[0]!r}")
    unknown = [column for column in header[1:] if column not in NUSAX_COLUMNS]
    if unknown:
        raise ValueError(f"{path.name}: unknown language columns {unknown}")
    ids = tuple(row[0] for row in body)
    if len(set(ids)) != len(ids):
        raise ValueError(f"{path.name}: sentence ids are not unique")
    texts = {
        NUSAX_COLUMNS[column]: tuple(row[index].strip() for row in body)
        for index, column in enumerate(header)
        if index > 0
    }
    return Split(name=name, ids=ids, texts=texts)


SENTIMENT_FILE = "sentiment/indonesian/test.csv"
SENTIMENTS: tuple[str, ...] = ("positive", "neutral", "negative")


def load_sentiment(split: Split, data_dir: Path = DATA_DIR) -> tuple[str, ...]:
    """The sentiment label of every sentence of the test split, in the split's order.

    NusaX-Senti lists the same Indonesian sentences in the same order as the
    MT test split, under its own ids. Every row is checked against the MT
    Indonesian text, so a label can never be attached to the wrong sentence.
    """
    if split.name != "test":
        raise ValueError("sentiment labels are only copied for the test split")
    path = data_dir / SENTIMENT_FILE
    verify(path, data_dir)
    with path.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    if len(rows) != len(split):
        raise ValueError(f"{SENTIMENT_FILE}: {len(rows)} rows for {len(split)} sentences")
    for position, row in enumerate(rows):
        if row["text"].strip() != split.texts[PIVOT][position]:
            raise ValueError(
                f"{SENTIMENT_FILE}: row {position + 1} is not sentence {split.ids[position]}"
            )
        if row["label"] not in SENTIMENTS:
            raise ValueError(f"{SENTIMENT_FILE}: unknown label {row['label']!r}")
    return tuple(row["label"] for row in rows)


def attribution() -> dict[str, str]:
    """Attribution fields for any result that quotes NusaX sentences."""
    return {
        "dataset": "NusaX (machine translation split)",
        "citation": NUSAX_CITATION,
        "paper": NUSAX_PAPER,
        "source": NUSAX_REPOSITORY,
        "commit": NUSAX_COMMIT,
        "licence": NUSAX_LICENCE,
        "licence_url": NUSAX_LICENCE_URL,
        "changes": "Sentences are quoted unchanged, apart from removing surrounding whitespace.",
    }
