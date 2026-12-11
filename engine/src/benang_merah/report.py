"""A readable Markdown report of a clusters document, in Indonesian or English.

Original words come first. A reading aid is printed after them with a label
that says where it comes from, so it is never mistaken for the author's words.
"""

from __future__ import annotations

from typing import Any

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
        "flagged": "Perlu dilihat",
        "languages": "Bahasa asli",
        "run": "Dibuat {when} dengan model `{model}`, ambang kemiripan {threshold}.",
        "auto": "otomatis",
        "fixed": "tetap",
        "groups": "Kelompok",
        "no_groups": "Tidak ada kelompok.",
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
        },
    },
    "en": {
        "title": "Benang Merah report",
        "question": "Question",
        "summary": "Summary",
        "total": "Proposals",
        "grouped": "In a group",
        "unique": "Unique voices",
        "flagged": "Need a look",
        "languages": "Original languages",
        "run": "Made {when} with model `{model}`, similarity threshold {threshold}.",
        "auto": "automatic",
        "fixed": "fixed",
        "groups": "Groups",
        "no_groups": "No groups.",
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
        },
    },
}


def _lang(code: str, ui: str) -> str:
    return LANGUAGES[ui].get(code, code)


def _langs(counts: dict[str, int], ui: str) -> str:
    return ", ".join(f"{_lang(code, ui)} {n}" for code, n in counts.items())


def _quote(text: str) -> str:
    return "\n".join(f"> {line}" if line else ">" for line in text.splitlines())


def _excerpt(item: dict[str, Any], ui: str) -> list[str]:
    t = TEXT[ui]
    lines = [_quote(f"**[{_lang(item['lang'], ui)}]** {item['text']}")]
    gloss = item.get("gloss")
    if gloss:
        if gloss["source"] == "author":
            label = t["author"].format(lang=_lang(gloss["lang"], ui))
        else:
            label = t["dictionary"]
        lines.append(">")
        lines.append(_quote(f"*{label}:* {gloss['text']}"))
    notes = [t[key] for key in ("masked", "truncated") if item.get(key)]
    if notes:
        lines.append(">")
        lines.append(_quote(f"*{' '.join(notes)}*"))
    source = f"`{item['response_id']}`"
    if item.get("url"):
        source = f"[{item['response_id']}]({item['url']})"
    lines.append(f"\n{source}\n")
    return lines


def render(doc: dict[str, Any], ui: str = "id") -> str:
    """Markdown text for ``doc`` with headings and labels in ``ui`` (``id`` or ``en``)."""
    if ui not in TEXT:
        raise ValueError("ui must be id or en")
    t = TEXT[ui]
    out: list[str] = [f"# {t['title']}", ""]
    wikithon = doc["wikithon"]
    question = wikithon.get("question", {})
    ordered = sorted(question, key=lambda code: (code != ui, code != "id", code))
    out.append(f"**{t['question']}** (`{wikithon['id']}`)")
    out.append("")
    for code in ordered:
        out.append(f"- {_lang(code, ui)}: {question[code]}")
    out.append("")

    summary = doc["summary"]
    out += [f"## {t['summary']}", "", "| | |", "|---|---|"]
    out.append(f"| {t['total']} | {summary['responses_total']} |")
    out.append(f"| {t['grouped']} | {summary['responses_grouped']} |")
    out.append(f"| {t['unique']} | {summary['responses_unique']} |")
    out.append(f"| {t['flagged']} | {summary['responses_flagged']} |")
    out.append(f"| {t['languages']} | {_langs(summary['languages'], ui)} |")
    out.append("")
    settings = doc["generator"].get("settings", {})
    threshold = settings.get("threshold", {})
    value = threshold.get("value")
    shown = f"{value:.2f}" if isinstance(value, int | float) else "?"
    mode = threshold.get("mode")
    if mode in ("auto", "fixed"):
        shown += f" ({t[mode]})"
    out.append(
        t["run"].format(
            when=doc["generated_at"], model=doc["generator"]["embedding"], threshold=shown
        )
    )
    out.append("")

    out += [f"## {t['groups']}", ""]
    if not doc["groups"]:
        out += [t["no_groups"], ""]
    for item in doc["groups"]:
        label = " / ".join(item["label"]["text"].values()) or item["id"]
        source = t["label_auto"] if item["label"]["source"] == "auto" else t["label_curator"]
        status = t["status"][item["curation"]["status"]]
        out.append(f"### {item['id']}: {label}")
        out.append("")
        out.append(f"*{source}, {status}*")
        out.append("")
        cohesion = item.get("cohesion")
        out.append(
            t["members"].format(
                size=item["size"],
                langs=_langs(item["languages"], ui),
                cohesion=f"{cohesion:.2f}" if cohesion is not None else "?",
            )
        )
        out.append("")
        if item["keywords"]:
            out += [f"{t['keywords']}: {', '.join(item['keywords'])}", ""]
        out += [f"**{t['examples']}**", ""]
        for rep in item["representatives"]:
            out += _excerpt(rep, ui)
        members = ", ".join(f"`{m}`" for m in item["members"])
        out += [f"{t['all_members']}: {members}", ""]

    out += [f"## {t['unique']}", "", t["unique_note"], ""]
    if not doc["unique"]:
        out += [t["none"], ""]
    for item in doc["unique"]:
        out += _excerpt(item, ui)

    out += [f"## {t['flagged']}", "", t["flags_note"], ""]
    if not doc["flags"]:
        out += [t["none"], ""]
    for flag in doc["flags"]:
        reasons = ", ".join(t["reasons"][r] for r in flag["reasons"])
        line = f"- `{flag['response_id']}`: {reasons}"
        if flag.get("duplicate_of"):
            line += f" ({t['duplicate_of'].format(other='`' + flag['duplicate_of'] + '`')})"
        out.append(line)
    out.append("")
    return "\n".join(out).rstrip() + "\n"
