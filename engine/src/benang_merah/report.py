"""A readable Markdown report of a clusters document, in Indonesian or English.

Original words come first. A reading aid is printed after them with a label
that says where it comes from, so it is never mistaken for the author's words.

Numbers are written with the separators of the report's language, as the
wiki and the demo write them: 0,28 and 2.209 in Indonesian, 0.28 and 2,209 in
English. Ids and other strings from the document are printed as they are.

The summary counts the proposals with no text when there are any: by the
accounting rule in docs/data-format.md they are in no group and not among the
unique voices, so the summary adds up only with them.

Before the groups, the report says in plain words whether the proposals look
more alike than chance, when the result records it (``chance.py``). Above the
flags, it says when the duplicate check stopped at its limit on work, and how
many proposals it did not check (``duplicates.py``).

A result kept on a wiki holds pointers to the proposals, not their words. The
report then says so once and lists each proposal by its id and language,
linked to its page when the pointer gives its address. It never prints an
empty quote.

Every string taken from the document is escaped, so a proposal, an id or a
label edited by hand can never become a link, a heading or HTML in the
report. Only ``http`` and ``https`` addresses become links. A direction
control in any of them is written as its code, such as ``[U+202E]``, so it
cannot turn a line around unseen.
"""

from __future__ import annotations

import re
import urllib.parse
from typing import Any

from .responses import is_web_url
from .textutil import DIRECTION_CONTROLS

LANGUAGES: dict[str, dict[str, str]] = {
    "id": {
        "id": "Indonesia",
        "en": "Inggris",
        "jv": "Jawa",
        "su": "Sunda",
        "ban": "Bali",
        "bjn": "Banjar",
        "bug": "Bugis",
        "mad": "Madura",
        "mak": "Makassar",
        "sas": "Sasak",
        "ace": "Aceh",
        "min": "Minangkabau",
        "bbc": "Batak Toba",
        "nij": "Ngaju",
    },
    "en": {
        "id": "Indonesian",
        "en": "English",
        "jv": "Javanese",
        "su": "Sundanese",
        "ban": "Balinese",
        "bjn": "Banjar",
        "bug": "Buginese",
        "mad": "Madurese",
        "mak": "Makassarese",
        "sas": "Sasak",
        "ace": "Acehnese",
        "min": "Minangkabau",
        "bbc": "Toba Batak",
        "nij": "Ngaju",
    },
}

TEXT: dict[str, dict[str, Any]] = {
    "id": {
        "title": "Laporan Benang Merah",
        "question": "Pertanyaan",
        "summary": "Ringkasan",
        "total": "Usulan",
        "grouped": "Masuk kelompok",
        "unique": "Suara unik",
        "no_text": "Tanpa teks",
        "flagged": "Perlu dilihat",
        "unchecked": (
            "Pemeriksaan duplikat berhenti di batas kerjanya sebelum membandingkan setiap usulan "
            "dengan semua usulan sebelumnya. Usulan yang belum diperiksa: {count}. Sebagian di "
            "antaranya mungkin duplikat yang belum ditandai."
        ),
        "languages": "Bahasa asli",
        "run": "Dibuat {when} dengan model {model}, ambang kemiripan {threshold}.",
        "auto": "otomatis",
        "fixed": "tetap",
        "groups": "Kelompok",
        "no_groups": "Tidak ada kelompok.",
        "chance_unrelated": (
            "Usulan-usulan ini tidak lebih mirip daripada teks yang tidak berkaitan, yang hanya "
            "mirip secara kebetulan, jadi anggap kelompok yang disarankan sebagai petunjuk "
            "lemah: {observed} dari {pairs} pasangannya punya kemiripan paling sedikit {floor}, "
            "batas bawah model, sementara kalimat yang berbeda sudah memberi sekitar {expected}, "
            "dan peluang kebetulan saja memberi sebanyak itu atau lebih adalah {p}."
        ),
        "chance_related": (
            "Usulan-usulan ini lebih mirip daripada teks yang tidak berkaitan, yang hanya mirip "
            "secara kebetulan: {observed} dari {pairs} pasangannya punya kemiripan paling "
            "sedikit {floor}, batas bawah model, sementara kalimat yang berbeda hanya memberi "
            "sekitar {expected}, dan peluang kebetulan saja memberi sebanyak itu atau lebih "
            "adalah {p}."
        ),
        "chance_no_shares": (
            "Dengan model ini mesin belum bisa mengatakan apakah usulan-usulan ini lebih mirip "
            "daripada kebetulan: belum diukur seberapa sering kalimat yang berbeda mencapai "
            "batas bawahnya."
        ),
        "chance_no_pairs": (
            "Mesin membandingkan kurang dari dua usulan yang bukan salinan satu sama lain, jadi "
            "tidak bisa mengatakan apakah usulan-usulan ini lebih mirip daripada kebetulan."
        ),
        "below_one": "kurang dari 1%",
        "label_auto": "label yang disarankan mesin",
        "label_curator": "label kurator",
        "members": "{size} usulan ({langs}), kekompakan {cohesion}",
        "keywords": "Kata kunci",
        "examples": "Contoh usulan",
        "all_members": "Semua anggota",
        "author": "Versi penulis sendiri dalam bahasa {lang}",
        "dictionary": "Glosa kata dari kamus, bukan terjemahan",
        "masked": (
            "Sebagian kata disembunyikan di sini sampai ada orang yang membaca usulan ini "
            "di halamannya."
        ),
        "truncated": "Dipendekkan di sini; usulan lengkapnya ada di halamannya.",
        "pointers": (
            "Hasil ini memuat penunjuk ke usulan, bukan kata-katanya, seperti hasil yang "
            "disimpan di wiki. Setiap usulan dicantumkan dengan id dan bahasa aslinya; "
            "kata-katanya ada di halaman usulan itu."
        ),
        "unique_note": (
            "Usulan yang tidak masuk kelompok mana pun. "
            "Tetap dicatat, karena satu suara pun bisa penting."
        ),
        "none": "Tidak ada.",
        "flags_note": "Tanda hanya saran untuk dilihat manusia. Tidak ada usulan yang dihapus.",
        "duplicate_of": "mirip dengan {other}",
        "status": {
            "auto": "belum ditinjau",
            "confirmed": "dikonfirmasi",
            "merged": "digabung",
            "rejected": "ditolak",
        },
        "reasons": {
            "empty": "kosong",
            "too_short": "terlalu pendek",
            "placeholder": "isian bawaan",
            "duplicate": "duplikat",
            "field_mismatch": "bahasa tidak sesuai kolom",
            "personal_data": "tampak seperti data pribadi",
            "link": "ada tautan",
            "needs_care": "ada kata yang perlu dibaca dulu",
            "unscreened_script": "aksaranya tidak bisa diperiksa per kata",
            "too_long": "terlalu panjang untuk dibaca utuh",
            "unreadable_script": "aksaranya tidak terbaca mesin",
        },
    },
    "en": {
        "title": "Benang Merah report",
        "question": "Question",
        "summary": "Summary",
        "total": "Proposals",
        "grouped": "In a group",
        "unique": "Unique voices",
        "no_text": "With no text",
        "flagged": "Need a look",
        "unchecked": (
            "The duplicate check stopped at its limit on work before it compared every proposal "
            "with all the earlier ones. Proposals it did not check: {count}. Some of them may be "
            "duplicates that are not flagged."
        ),
        "languages": "Original languages",
        "run": "Made {when} with model {model}, similarity threshold {threshold}.",
        "auto": "automatic",
        "fixed": "fixed",
        "groups": "Groups",
        "no_groups": "No groups.",
        "chance_unrelated": (
            "These proposals are not more alike than unrelated texts would be by chance, so read "
            "the suggested groups as weak hints: {observed} of their {pairs} pairs have a "
            "similarity of at least {floor}, the model's floor, where different sentences would "
            "give about {expected}, and chance alone gives as many or more {p} of the time."
        ),
        "chance_related": (
            "These proposals are more alike than unrelated texts would be by chance: {observed} "
            "of their {pairs} pairs have a similarity of at least {floor}, the model's floor, "
            "where different sentences would give about {expected}, and chance alone gives as "
            "many or more {p} of the time."
        ),
        "chance_no_shares": (
            "With this model the engine cannot say yet whether these proposals are more alike "
            "than chance: how often different sentences reach its floor has not been measured."
        ),
        "chance_no_pairs": (
            "The engine compared fewer than two proposals that are not copies of each other, so "
            "it cannot say whether they are more alike than chance."
        ),
        "below_one": "less than 1%",
        "label_auto": "label suggested by the engine",
        "label_curator": "curator's label",
        "members": "{size} proposals ({langs}), cohesion {cohesion}",
        "keywords": "Keywords",
        "examples": "Example proposals",
        "all_members": "All members",
        "author": "The author's own version in {lang}",
        "dictionary": "Word glosses from a dictionary, not a translation",
        "masked": "Some words are hidden here until a person has read this proposal on its page.",
        "truncated": "Shortened here; the whole proposal is on its page.",
        "pointers": (
            "This result holds pointers to the proposals, not their words, as results kept on "
            "a wiki do. Each proposal is listed by its id and the language it was written in; "
            "its words are on its page."
        ),
        "unique_note": (
            "Proposals that joined no group. They are kept on purpose: a single voice can matter."
        ),
        "none": "None.",
        "flags_note": "Flags are suggestions for a human look. Nothing has been deleted.",
        "duplicate_of": "similar to {other}",
        "status": {
            "auto": "not reviewed",
            "confirmed": "confirmed",
            "merged": "merged",
            "rejected": "rejected",
        },
        "reasons": {
            "empty": "empty",
            "too_short": "too short",
            "placeholder": "form default",
            "duplicate": "duplicate",
            "field_mismatch": "language does not match the field",
            "personal_data": "looks like personal data",
            "link": "has a link",
            "needs_care": "has words to read first",
            "unscreened_script": "in a script screening cannot read word by word",
            "too_long": "too long to read in full",
            "unreadable_script": "in a script the model cannot read",
        },
    },
}


# Characters that Markdown or HTML act on anywhere in a line, and marks that
# start a heading, list or quote at the beginning of one.
_INLINE = re.compile(r"([\\`*_\[\]<>&~|$])")
_LINE_MARK = re.compile(r"^(\s*)([-+=#])")
_LINE_NUMBER = re.compile(r"^(\s*\d+)([.)])")
_SHOWN = {ord(char): f"[U+{ord(char):04X}]" for char in DIRECTION_CONTROLS}


def _shown(text: object) -> str:
    """``text`` with each direction control written as its code, such as [U+202E]."""
    return str(text).translate(_SHOWN)


def _md(text: object, *, inline: bool = True) -> str:
    """``text`` escaped so that it reads as written. Inline text is kept on one line."""
    value = _shown(text)
    if inline:
        value = " ".join(value.split())
    lines = []
    for line in value.splitlines() or [""]:
        line = _INLINE.sub(r"\\\1", line)
        line = _LINE_NUMBER.sub(r"\1\\\2", line)
        lines.append(_LINE_MARK.sub(r"\1\\\2", line))
    return "\n".join(lines)


def _code(text: object) -> str:
    """``text`` as a code span, with a fence longer than any run of backticks inside it."""
    value = re.sub(r"[\r\n]+", " ", _shown(text))
    fence = "`" * (max(map(len, re.findall("`+", value)), default=0) + 1)
    padded = value[:1] == "`" or value[-1:] == "`" or (value[:1] == value[-1:] == " ")
    pad = " " if padded and value.strip() else ""
    return f"{fence}{pad}{value}{pad}{fence}"


def _link(text: object, url: object) -> str | None:
    """A Markdown link to ``url`` when it is a web address, otherwise None."""
    if not isinstance(url, str) or not is_web_url(url):
        return None
    target = urllib.parse.quote(url, safe="!#$%&'*+,/:;=?@~")  # encodes ( ) and spaces
    return f"[{_md(text)}]({target})"


def _lang(code: object, ui: str) -> str:
    if not isinstance(code, str):
        return _md(code)
    names = LANGUAGES[ui]
    language, dash, _ = code.partition("-")
    if code not in names and dash and language in names:
        # A code with a script, such as ban-bali: the language, then the code.
        return f"{names[language]} ({_md(code)})"
    return names.get(code, _md(code))


def _langs(counts: object, ui: str) -> str:
    if not isinstance(counts, dict):
        return "?"
    return ", ".join(f"{_lang(code, ui)} {_amount(n, ui)}" for code, n in counts.items())


def _quote(text: str) -> str:
    return "\n".join(f"> {line}" if line else ">" for line in text.splitlines())


def _has_words(item: dict[str, Any]) -> bool:
    """Whether an excerpt holds the proposal's words, not only a pointer to it."""
    text = item.get("text")
    return text is not None and str(text).strip() != ""


def _pointer(item: dict[str, Any], ui: str) -> str:
    """A proposal without its words: its id, linked to its page when the pointer
    gives the address, and its language."""
    rid = item.get("response_id", "?")
    source = _link(rid, item.get("url")) or _code(rid)
    return f"- {source} ({_lang(item.get('lang'), ui)})"


def _excerpts(items: list[dict[str, Any]], ui: str) -> list[str]:
    """Each excerpt as a quote, or as a line of a list when it holds no words."""
    lines: list[str] = []
    listing = False
    for item in items:
        if _has_words(item):
            if listing:
                lines.append("")
            lines += _excerpt(item, ui)
            listing = False
        else:
            lines.append(_pointer(item, ui))
            listing = True
    if listing:
        lines.append("")
    return lines


def _excerpt(item: dict[str, Any], ui: str) -> list[str]:
    t = TEXT[ui]
    text = _md(item.get("text", ""), inline=False)
    lines = [_quote(f"**[{_lang(item.get('lang'), ui)}]** {text}")]
    gloss = item.get("gloss")
    if isinstance(gloss, dict) and gloss.get("text"):
        if gloss.get("source") == "author":
            label = t["author"].format(lang=_lang(gloss.get("lang"), ui))
        else:
            label = t["dictionary"]
        lines.append(">")
        lines.append(_quote(f"*{label}:* {_md(gloss['text'], inline=False)}"))
    notes = [t[key] for key in ("masked", "truncated") if item.get(key) is True]
    if notes:
        lines.append(">")
        lines.append(_quote(f"*{' '.join(notes)}*"))
    rid = item.get("response_id", "?")
    source = _link(rid, item.get("url")) or _code(rid)
    lines.append(f"\n{source}\n")
    return lines


_ID_SEPARATORS = str.maketrans(",.", ".,")


def _number(value: int | float, ui: str, digits: int = 0) -> str:
    """value with the separators of the report's language: 2,209.5 in English,
    2.209,5 in Indonesian."""
    text = f"{value:,.{digits}f}"
    return text.translate(_ID_SEPARATORS) if ui == "id" else text


def _count(value: object, ui: str) -> str:
    """A whole count, or ? when the document holds something else."""
    return _number(value, ui) if isinstance(value, int) and not isinstance(value, bool) else "?"


def _amount(value: object, ui: str) -> str:
    """A whole count, or whatever the document holds instead, escaped."""
    if isinstance(value, int) and not isinstance(value, bool):
        return _number(value, ui)
    return _md(value)


def _decimal(value: object, ui: str) -> str:
    """A similarity, threshold or cohesion, with two decimals, or ?."""
    if isinstance(value, int | float) and not isinstance(value, bool):
        return _number(value, ui, 2)
    return "?"


def _about(value: object, ui: str) -> str:
    """A count chance would give: whole from 10, with one decimal below."""
    if isinstance(value, int | float) and not isinstance(value, bool):
        return _number(value, ui, 0 if value >= 10 else 1)
    return "?"


def _percent(value: object, ui: str) -> str:
    if not isinstance(value, int | float) or isinstance(value, bool):
        return "?"
    return TEXT[ui]["below_one"] if value < 0.005 else f"{value:.0%}"


def _chance(doc: dict[str, Any], ui: str) -> list[str]:
    """Whether the proposals look more alike than chance, in plain words, as a
    paragraph; nothing for a result that does not record it."""
    found = doc.get("chance")
    if not isinstance(found, dict):
        return []
    t = TEXT[ui]
    if found.get("available") is not True:
        key = "chance_no_pairs" if found.get("reason") == "no_pairs" else "chance_no_shares"
        return [t[key], ""]
    floor = ((doc["generator"].get("settings") or {}).get("threshold") or {}).get("floor")
    key = "chance_unrelated" if found.get("unrelated") is True else "chance_related"
    text = t[key].format(
        observed=_count(found.get("at_or_above_floor"), ui),
        pairs=_count(found.get("pairs"), ui),
        floor=_decimal(floor, ui),
        expected=_about(found.get("by_chance"), ui),
        p=_percent(found.get("p"), ui),
    )
    return [text, ""]


def without_text(doc: dict[str, Any]) -> int:
    """How many proposals the result flags as having no text (``empty``).

    They are in no group and not among the unique voices, so the counts of a
    summary add up only with them.
    """
    return sum(1 for flag in doc.get("flags") or [] if "empty" in (flag.get("reasons") or []))


def render(doc: dict[str, Any], ui: str = "id") -> str:
    """Markdown text for ``doc`` with headings and labels in ``ui`` (``id`` or ``en``)."""
    if ui not in TEXT:
        raise ValueError("ui must be id or en")
    t = TEXT[ui]
    out: list[str] = [f"# {t['title']}", ""]
    wikithon = doc["wikithon"]
    question = wikithon.get("question") or {}
    ordered = sorted(question, key=lambda code: (code != ui, code != "id", code))
    out.append(f"**{t['question']}** ({_code(wikithon.get('id', '?'))})")
    out.append("")
    for code in ordered:
        out.append(f"- {_lang(code, ui)}: {_md(question[code])}")
    out.append("")

    summary = doc["summary"]
    out += [f"## {t['summary']}", "", "| | |", "|---|---|"]
    rows = [
        (t[name], summary.get(key, "?"))
        for key, name in (
            ("responses_total", "total"),
            ("responses_grouped", "grouped"),
            ("responses_unique", "unique"),
        )
    ]
    if empty := without_text(doc):
        rows.append((t["no_text"], empty))
    rows.append((t["flagged"], summary.get("responses_flagged", "?")))
    for name, value in rows:
        out.append(f"| {name} | {_amount(value, ui)} |")
    out.append(f"| {t['languages']} | {_langs(summary.get('languages'), ui)} |")
    out.append("")
    generator = doc["generator"]
    settings = generator.get("settings") or {}
    threshold = settings.get("threshold") or {}
    value = threshold.get("value")
    shown = _decimal(value, ui)
    mode = threshold.get("mode")
    if mode in ("auto", "fixed"):
        shown += f" ({t[mode]})"
    out.append(
        t["run"].format(
            when=_md(doc["generated_at"]),
            model=_code(generator.get("embedding", "?")),
            threshold=shown,
        )
    )
    out.append("")
    excerpts = [
        *(rep for item in doc["groups"] for rep in item.get("representatives") or []),
        *doc["unique"],
    ]
    if excerpts and not any(_has_words(item) for item in excerpts):
        out += [t["pointers"], ""]

    out += [f"## {t['groups']}", ""]
    out += _chance(doc, ui)
    if not doc["groups"]:
        out += [t["no_groups"], ""]
    for item in doc["groups"]:
        label = item.get("label") or {}
        texts = label.get("text") or {}
        gid = _md(item.get("id", "?"))
        shown_label = " / ".join(_md(text) for text in texts.values()) or gid
        source = t["label_auto"] if label.get("source", "auto") == "auto" else t["label_curator"]
        status = (item.get("curation") or {}).get("status", "auto")
        out.append(f"### {gid}: {shown_label}")
        out.append("")
        out.append(f"*{source}, {t['status'].get(status) or _md(status)}*")
        out.append("")
        cohesion = item.get("cohesion")
        out.append(
            t["members"].format(
                size=_amount(item.get("size", "?"), ui),
                langs=_langs(item.get("languages"), ui),
                cohesion=_decimal(cohesion, ui),
            )
        )
        out.append("")
        keywords = item.get("keywords") or []
        if keywords:
            out += [f"{t['keywords']}: {', '.join(_md(word) for word in keywords)}", ""]
        out += [f"**{t['examples']}**", ""]
        out += _excerpts(item.get("representatives") or [], ui)
        members = ", ".join(_code(m) for m in item.get("members") or [])
        out += [f"{t['all_members']}: {members}", ""]

    out += [f"## {t['unique']}", "", t["unique_note"], ""]
    if not doc["unique"]:
        out += [t["none"], ""]
    out += _excerpts(doc["unique"], ui)

    out += [f"## {t['flagged']}", "", t["flags_note"], ""]
    unchecked = summary.get("responses_unchecked_for_duplicates")
    if unchecked:
        out += [t["unchecked"].format(count=_count(unchecked, ui)), ""]
    if not doc["flags"]:
        out += [t["none"], ""]
    for flag in doc["flags"]:
        reasons = ", ".join(t["reasons"].get(r) or _md(r) for r in flag.get("reasons") or [])
        line = f"- {_code(flag.get('response_id', '?'))}: {reasons}"
        if flag.get("duplicate_of"):
            line += f" ({t['duplicate_of'].format(other=_code(flag['duplicate_of']))})"
        out.append(line)
    out.append("")
    return "\n".join(out).rstrip() + "\n"
