"""Read Balinese, Javanese, Buginese (Lontara) and Makasar script in Latin letters, by rule.

The default model's tokenizer knows no letter of these scripts. Every word
written in one of them becomes a single unknown token, so two different
proposals of the same length look the same to the model. :func:`read` writes
the script in Latin letters, for matching only: what people see is always the
author's own text.

Balinese and Javanese
---------------------
Both are abugidas of the same family (Unicode blocks U+1B00 to U+1B7F and
U+A980 to U+A9DF). A consonant letter carries the vowel a, unless a vowel
sign replaces it or a virama (Javanese pangkon, Balinese adeg-adeg) removes
it; a consonant after a virama is the next consonant of a cluster, drawn
below the line (pasangan, gantungan). Cluster signs add r (cakra), y
(pengkal) or re (keret), and final signs close a syllable with ng (cecak,
cecek), r (layar, surang) or h (wignyan, bisah). Three dots above (cecak
telu, rerekan) turn a letter into a sound from Arabic or Dutch, such as f or
z. Murda letters, the script's honorific capitals, are read like the plain
letters.

The Latin letters follow the ALA-LC romanization tables of the Library of
Congress, "Javanese, Sundanese, and Madurese" (2011) and "Balinese" (2012
version), https://www.loc.gov/catdir/cpso/roman.html. Those tables write
consonants as everyday Latin Javanese and Balinese do (ny, ng, dh, th) and
leave long vowels unmarked. Two of their rules matter most here:

- ha is only a seat for a vowel at the start of a word and between vowels,
  so it is read without h: ꦲꦶꦏꦶ is iki and ꦠꦲꦸꦤ꧀ is taun. The tables keep
  the h of a root that ends in h before a suffix (omahe) and send other
  doubts to a dictionary. This module has none, so it reads ꦲꦺꦴꦩꦲꦺ as omae,
  and an h at the start of a borrowed word is lost (ꦲꦏ꧀ is ak, not hak).
- nya without a vowel before ca or ja is n: ꦥꦚ꧀ꦕ is panca.

Where the tables use letters the model rarely saw, this module writes what
everyday Latin spelling writes: the pepet vowel is e, not ĕ; Indic letters
lose their dots (ṭa, ḍa and ṇa are ta, da and na); ña is nya; and Balinese
taling is é, as Balinese is written in Latin letters, while Javanese taling
stays e, as in the Javanese table.

Lontara and Makasar
-------------------
The Buginese script, called Lontara, and the Makasar script (U+1A00 to
U+1A1F and U+11EE0 to U+11EFF) write open syllables only. There is no sign
for a final consonant (no -ng, no -k, no glottal stop), for a doubled
consonant or for a cluster, so one written word stands for several spoken
ones: ᨅᨒᨗ can be bali, balli, balik or baling. Read by rule, a Buginese
sentence keeps its vowels and the first consonant of each syllable, and
loses the rest: Latin Buginese makkokkoe comes back as makokoe, and taung as
tau. The reading is a guess at the spelling, never the spelling; how much it
still helps matching is measured in docs/evaluation.md. Buginese ha is a
real h (the script has a separate seat for vowels), and Makasar has no h.

Writing in script
-----------------
:func:`write` puts Latin text into each script by the same rules: vowels at
the start of a word on the seat letter (or, in a capitalised word, as a
vowel letter, the way names are written), a vowel after i or u on ya or wa,
other vowel pairs on the seat, and numbers between pada pangkat in Javanese.
In Lontara and Makasar the final and doubled consonants are dropped. The
engine never uses it on proposals: the tests and the evaluation use it to
make script text from Latin text and to check what reading gives back.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Mapping
from dataclasses import dataclass, field

# Zero width non-joiner and joiner: they shape how letters join, not what
# they say.
_JOINERS = "\u200c\u200d"


@dataclass(frozen=True)
class Script:
    """How to read one script. Every key is a single character of the script."""

    key: str
    """Short name used in settings and messages."""
    name: str
    first: int
    """First code point of the script's Unicode block."""
    last: int
    consonants: Mapping[str, str]
    """Consonant letters, each with the Latin consonant it begins with."""
    seats: Mapping[str, str]
    """Letters that only hold a vowel, each with the consonant it is read as
    when no vowel follows (before a virama or a cluster sign), or ``""``."""
    vowels: Mapping[str, str] = field(default_factory=dict)
    """Vowel letters, which hold their own vowel."""
    syllables: Mapping[str, tuple[str, str]] = field(default_factory=dict)
    """Letters that hold a consonant and a vowel of their own, such as pa cerek (re)."""
    signs: Mapping[str, str] = field(default_factory=dict)
    """Vowel signs, each with what replaces the vowel a."""
    joins: Mapping[tuple[str, str], str] = field(default_factory=dict)
    """Two vowel signs that make one vowel, such as taling and tarung (o)."""
    medials: Mapping[str, str] = field(default_factory=dict)
    """Cluster signs, each with the consonant it adds before the vowel."""
    finals: Mapping[str, str] = field(default_factory=dict)
    """Signs that close a syllable with a consonant."""
    virama: str = ""
    nukta: str = ""
    borrowed: Mapping[str, str] = field(default_factory=dict)
    """Letters with the nukta (three dots above), each with its Latin consonant."""
    digits: Mapping[str, str] = field(default_factory=dict)
    punctuation: Mapping[str, str] = field(default_factory=dict)
    """Punctuation, each with its Latin mark, or ``""`` to leave it out."""
    repeat: str = ""
    """The sign that repeats the word before it (Javanese pangrangkep): what
    was read since the word started, or since the last repeat sign, so that
    a second sign repeats the next word and not the copy too."""

    def run_pattern(self) -> re.Pattern[str]:
        block = f"\\U{self.first:08x}-\\U{self.last:08x}"
        return re.compile(f"[{block}][{block}{_JOINERS}]*")


def _letters(names: str, base: int) -> dict[str, str]:
    """Consonants from ``"offset=latin ..."`` pairs, offsets counted from ``base``."""
    out: dict[str, str] = {}
    for pair in names.split():
        offset, latin = pair.split("=")
        out[chr(base + int(offset, 16))] = latin
    return out


def _digits(zero: int) -> dict[str, str]:
    return {chr(zero + n): str(n) for n in range(10)}


JAVANESE = Script(
    key="jawa",
    name="Javanese",
    first=0xA980,
    last=0xA9DF,
    consonants=_letters(
        # ka, ka sasak, ka murda, ga, ga murda, nga, ca, ca murda, ja, nya murda,
        # ja mahaprana, nya, tta (tha), tta mahaprana, dda (dha), dda mahaprana,
        # na murda, ta, ta murda, da, da mahaprana, na, pa, pa murda, ba, ba murda,
        # ma, ya, ra, ra agung, la, wa, sa murda, sa mahaprana, sa
        "0F=k 10=q 11=k 12=g 13=g 14=ng 15=c 16=c 17=j 18=ny 19=j 1A=ny 1B=th 1C=th "
        "1D=dh 1E=dh 1F=n 20=t 21=t 22=d 23=d 24=n 25=p 26=p 27=b 28=b 29=m 2A=y "
        "2B=r 2C=r 2D=l 2E=w 2F=s 30=s 31=s",
        0xA980,
    ),
    seats={"ꦲ": "h", "ꦄ": ""},  # ha, and the vowel letter a
    vowels={
        "ꦅ": "i",  # i kawi
        "ꦆ": "i",
        "ꦇ": "i",  # ii
        "ꦈ": "u",
        "ꦌ": "e",
        "ꦍ": "ai",
        "ꦎ": "o",
    },
    syllables={
        "ꦉ": ("r", "e"),  # pa cerek
        "ꦊ": ("l", "e"),  # nga lelet
        "ꦋ": ("l", "e"),  # nga lelet raswadi
    },
    signs={
        "ꦴ": "a",  # tarung alone: a long a, written as a
        "ꦵ": "a",  # tolong
        "ꦶ": "i",  # wulu
        "ꦷ": "i",  # wulu melik
        "ꦸ": "u",  # suku
        "ꦹ": "u",  # suku mendut
        "ꦺ": "e",  # taling
        "ꦻ": "ai",  # dirga mure
        "ꦼ": "e",  # pepet
        "ꦽ": "re",  # keret
    },
    joins={("ꦺ", "ꦴ"): "o", ("ꦺ", "ꦵ"): "o"},  # taling tarung
    medials={"ꦾ": "y", "ꦿ": "r"},  # pengkal, cakra
    finals={"ꦀ": "ng", "ꦁ": "ng", "ꦂ": "r", "ꦃ": "h"},
    virama="꧀",  # pangkon
    nukta="꦳",  # cecak telu
    borrowed={
        "ꦲ": "h",
        "ꦏ": "kh",
        "ꦢ": "dz",
        "ꦗ": "z",
        "ꦥ": "f",
        "ꦒ": "gh",
        "ꦔ": "'",
    },
    digits=_digits(0xA9D0),
    punctuation={
        "꧈": ",",  # pada lingsa
        "꧉": ".",  # pada lungsi
        "꧌": "(",  # pada piseleh
        "꧍": ")",
        # Rerenggan, pada andap, madya, luhur, windu, pangkat (which marks
        # numbers), adeg, adeg adeg, tirta tumetes and isen-isen frame or
        # open text; they are left out.
        **{chr(point): "" for point in (*range(0xA9C1, 0xA9C8), 0xA9CA, 0xA9CB, 0xA9DE, 0xA9DF)},
    },
    repeat="ꧏ",  # pangrangkep
)

BALINESE = Script(
    key="bali",
    name="Balinese",
    first=0x1B00,
    last=0x1B7F,
    consonants={
        **_letters(
            # ka, ka mahaprana, ga, ga gora, nga, ca, ca laca, ja, ja jera, nya,
            # ta latik, ta murda mahaprana, da murda alpaprana, da murda mahaprana,
            # na rambat, ta, ta tawa, da, da madu, na, pa, pa kapal, ba, ba kembang,
            # ma, ya, ra, la, wa, sa saga, sa sapa, sa
            "13=k 14=k 15=g 16=g 17=ng 18=c 19=c 1A=j 1B=j 1C=ny 1D=t 1E=t 1F=d 20=d "
            "21=n 22=t 23=t 24=d 25=dh 26=n 27=p 28=p 29=b 2A=b 2B=m 2C=y 2D=r 2E=l "
            "2F=w 30=s 31=s 32=s",
            0x1B00,
        ),
        # Letters added for Sasak, and the archaic jnya.
        **_letters("45=k 46=kh 47=ts 48=f 49=v 4A=z 4B=' 4C=jny", 0x1B00),
    },
    seats={"ᬳ": "h", "ᬅ": "k"},  # ha, and akara (with adeg-adeg, a glottal stop)
    vowels={
        "ᬆ": "a",
        "ᬇ": "i",
        "ᬈ": "i",
        "ᬉ": "u",
        "ᬊ": "u",
        "ᬏ": "é",
        "ᬐ": "ai",
        "ᬑ": "o",
        "ᬒ": "au",
    },
    syllables={
        "ᬋ": ("r", "e"),  # ra repa
        "ᬌ": ("r", "e"),
        "ᬍ": ("l", "e"),  # la lenga
        "ᬎ": ("l", "e"),
    },
    signs={
        "ᬵ": "a",  # tedung
        "ᬶ": "i",  # ulu
        "ᬷ": "i",  # ulu sari
        "ᬸ": "u",  # suku
        "ᬹ": "u",  # suku ilut
        "ᬺ": "re",  # ra repa
        "ᬻ": "re",
        "ᬼ": "le",  # la lenga
        "ᬽ": "le",
        "ᬾ": "é",  # taling
        "ᬿ": "ai",  # taling repa
        "ᭀ": "o",  # taling tedung
        "ᭁ": "au",  # taling repa tedung
        "ᭂ": "e",  # pepet
        "ᭃ": "eu",  # pepet tedung
    },
    # Normalised text has these as one character already; the pairs cover
    # text where something stands between the two signs.
    joins={
        ("ᬾ", "ᬵ"): "o",
        ("ᬿ", "ᬵ"): "au",
        ("ᭂ", "ᬵ"): "eu",
        ("ᬺ", "ᬵ"): "re",
        ("ᬼ", "ᬵ"): "le",
    },
    finals={
        "ᬀ": "m",  # ulu ricem
        "ᬁ": "ng",  # ulu candra
        "ᬂ": "ng",  # cecek
        "ᬃ": "r",  # surang
        "ᬄ": "h",  # bisah
    },
    virama="᭄",  # adeg-adeg
    nukta="᬴",  # rerekan
    borrowed={
        "ᬗ": "'",
        "ᬳ": "h",
        "ᬓ": "kh",
        "ᬧ": "f",
        "ᬚ": "z",
        "ᬕ": "gh",
    },
    digits=_digits(0x1B50),
    punctuation={
        "᭞": ",",  # carik siki
        "᭟": ".",  # carik pareren
        "᭝": ":",  # carik pamungkah
        "᭠": "-",  # pameneng
        "᭎": ";",  # inverted carik siki
        "᭏": ";",  # inverted carik pareren
        # Panti, pamada and windu open and close sections; the musical
        # symbols are notation, not words.
        **{chr(point): "" for point in (0x1B5A, 0x1B5B, 0x1B5C, *range(0x1B61, 0x1B80))},
    },
)

BUGINESE = Script(
    key="lontara",
    name="Buginese (Lontara)",
    first=0x1A00,
    last=0x1A1F,
    consonants=_letters(
        # ka, ga, nga, ngka, pa, ba, ma, mpa, ta, da, na, nra, ca, ja, nya, nyca,
        # ya, ra, la, va (read wa), sa, ha
        "00=k 01=g 02=ng 03=ngk 04=p 05=b 06=m 07=mp 08=t 09=d 0A=n 0B=nr 0C=c 0D=j "
        "0E=ny 0F=nc 10=y 11=r 12=l 13=w 14=s 16=h",
        0x1A00,
    ),
    seats={"ᨕ": ""},  # a
    signs={
        "ᨗ": "i",
        "ᨘ": "u",
        "ᨙ": "é",
        "ᨚ": "o",
        "ᨛ": "e",  # the Unicode name says ae; Buginese uses it for the pepet vowel
    },
    punctuation={"᨞": ".", "᨟": "."},  # pallawa, end of section
)

MAKASAR = Script(
    key="makasar",
    name="Makasar",
    first=0x11EE0,
    last=0x11EFF,
    consonants=_letters(
        # ka, ga, nga, pa, ba, ma, ta, da, na, ca, ja, nya, ya, ra, la, va (read wa), sa
        "0=k 1=g 2=ng 3=p 4=b 5=m 6=t 7=d 8=n 9=c A=j B=ny C=y D=r E=l F=w 10=s",
        0x11EE0,
    ),
    seats={"\U00011ef1": ""},  # a
    signs={"\U00011ef3": "i", "\U00011ef4": "u", "\U00011ef5": "e", "\U00011ef6": "o"},
    punctuation={"\U00011ef7": ".", "\U00011ef8": "."},  # passimbang, end of section
    repeat="\U00011ef2",  # angka
)

SCRIPTS: dict[str, Script] = {s.key: s for s in (BALINESE, JAVANESE, BUGINESE, MAKASAR)}
_PATTERNS = {key: script.run_pattern() for key, script in SCRIPTS.items()}


def scripts_in(text: str) -> list[str]:
    """Keys of the scripts of this module that ``text`` uses, in the order of ``SCRIPTS``."""
    return [key for key, pattern in _PATTERNS.items() if pattern.search(text)]


def read(text: str, scripts: tuple[str, ...] = tuple(SCRIPTS)) -> str:
    """``text`` with every run of the given scripts written in Latin letters.

    Everything else, Latin letters, spaces and punctuation included, is left
    exactly as it is.
    """
    for key in scripts:
        script = SCRIPTS[key]

        def reading(found: re.Match[str], script: Script = script) -> str:
            return _read_run(found.group(), script)

        text = _PATTERNS[key].sub(reading, text)
    return text


def _read_run(run: str, script: Script) -> str:
    """One unbroken run of a script in Latin letters, lower case."""
    chars = [c for c in unicodedata.normalize("NFC", run) if c not in _JOINERS]
    out: list[str] = []
    word = 0  # where the current word starts in ``out``, for the repeat sign
    vowel: str | None = None  # the vowel the last consonant still waits for
    sign = ""  # the last vowel sign, for two part vowels

    def close() -> None:
        nonlocal vowel, sign
        if vowel is not None:
            out.append(vowel)
        vowel, sign = None, ""

    # chars[index:letter] are punctuation and chars[letter] is not, so a run
    # of punctuation is looked through once, not once for each of its marks.
    letter = 0

    def starts_word(index: int) -> bool:
        """Whether a letter follows, so a comma or full stop needs a space after it."""
        nonlocal letter
        letter = max(letter, index)
        while letter < len(chars) and chars[letter] in script.punctuation:
            letter += 1
        if letter == len(chars):
            return False
        char = chars[letter]
        return not (char in script.digits or char in script.signs or char in script.finals)

    index = 0
    while index < len(chars):
        char = chars[index]
        after = chars[index + 1] if index + 1 < len(chars) else ""
        index += 1
        if script.nukta and after == script.nukta and char in script.borrowed:
            close()
            out.append(script.borrowed[char])
            vowel = "a"
            index += 1
        elif char in script.seats:
            close()
            # A seat is a consonant before a virama or a cluster sign, and ha
            # is h after a consonant (curhat): only at the start of a word and
            # between vowels is it just a seat.
            before = chars[index - 2] if index >= 2 else ""
            closing = before == script.virama or before in script.finals
            if (after and (after == script.virama or after in script.medials)) or (
                closing and script.seats[char] == "h"
            ):
                out.append(script.seats[char])
            vowel = "a"
        elif char in script.consonants:
            close()
            out.append(script.consonants[char])
            vowel = "a"
        elif char in script.vowels:
            close()
            vowel = script.vowels[char]
        elif char in script.syllables:
            close()
            consonant, vowel = script.syllables[char]
            out.append(consonant)
        elif char in script.signs:
            vowel = script.joins.get((sign, char), script.signs[char])
            sign = char
        elif char in script.medials:
            out.append(script.medials[char])
        elif char == script.virama:
            vowel, sign = None, ""
            # nya without a vowel before ca or ja is read n (panca, prenjak)
            if out and out[-1] == "ny" and script.consonants.get(after, "") in ("c", "j"):
                out[-1] = "n"
        elif char in script.finals:
            close()
            out.append(script.finals[char])
        elif char == script.nukta:
            continue  # on a letter that has no borrowed sound: read the letter
        elif char in script.digits:
            close()
            out.append(script.digits[char])
        elif char == script.repeat:
            close()
            repeated = "".join(out[word:])
            if repeated:
                out.append("-" + repeated)
            word = len(out)
        else:
            close()
            mark = script.punctuation.get(char, "")
            if mark:
                out.append(mark)
                if mark in ",.;:" and starts_word(index):
                    out.append(" ")
            word = len(out)
    close()
    return "".join(out)


# Writing Latin text in script ---------------------------------------------

_VOWELS = frozenset("aiueéo")
_DIGRAPHS = ("ng", "ny", "dh", "th", "kh", "gh", "dz")
_SPELLING = str.maketrans({"è": "é", "ê": "e", "x": "ks", "q": "k"})
_TOKENS = re.compile(r"(?P<word>[^\W\d_]+)|(?P<number>\d+(?:[.,]\d+)*)|(?P<space>\s+)|(?P<other>.)")
# Consonants that close the syllable before them rather than start a cluster
# with the r, l, y or w after them (per-lu, not pe-rlu).
_CLOSING = frozenset(("r", "l", "y", "w", "h", "ng"))
_NASALS = frozenset(("m", "n", "ng", "ny"))


def _pairs(spec: str) -> dict[str, str]:
    """A table from ``"latin=script ..."`` pairs."""
    return dict(pair.split("=", 1) for pair in spec.split())


@dataclass(frozen=True)
class Spelling:
    """How to write Latin letters in one script."""

    letters: Mapping[str, str]
    seat: str
    signs: Mapping[str, str]
    """Vowel signs; the vowel a has none."""
    capitals: Mapping[str, str] = field(default_factory=dict)
    """Vowel letters for a vowel that starts a capitalised word (a name)."""
    finals: Mapping[str, str] = field(default_factory=dict)
    virama: str = ""
    medials: Mapping[str, str] = field(default_factory=dict)
    """Cluster signs for r and y after a consonant."""
    cluster_re: str = ""
    """One sign for r and the pepet vowel after a consonant (keret, ra repa)."""
    syllables: Mapping[str, str] = field(default_factory=dict)
    """Letters for r or l with the pepet vowel (pa cerek, nga lelet, ra repa, la lenga)."""
    prenasal: Mapping[str, str] = field(default_factory=dict)
    """Letters for a nasal and a consonant together (Lontara ngka, mpa, nra, nca)."""
    digits: str = ""
    number_mark: str = ""
    """Written before and after a number (Javanese pada pangkat)."""
    punctuation: Mapping[str, str] = field(default_factory=dict)
    silent: frozenset[str] = frozenset()
    """Latin consonants the script has no letter for, left out (Makasar h)."""


SPELLINGS: dict[str, Spelling] = {
    "jawa": Spelling(
        letters=_pairs(
            "h=ꦲ n=ꦤ c=ꦕ r=ꦫ k=ꦏ d=ꦢ t=ꦠ s=ꦱ w=ꦮ l=ꦭ p=ꦥ dh=ꦝ j=ꦗ y=ꦪ ny=ꦚ m=ꦩ g=ꦒ b=ꦧ "
            "th=ꦛ ng=ꦔ f=ꦥ꦳ z=ꦗ꦳ kh=ꦏ꦳ gh=ꦒ꦳ dz=ꦢ꦳ v=ꦮ"
        ),
        seat="ꦲ",
        signs=_pairs("i=ꦶ u=ꦸ e=ꦼ é=ꦺ o=ꦺꦴ"),
        capitals=_pairs("a=ꦄ i=ꦆ u=ꦈ é=ꦌ o=ꦎ"),
        finals=_pairs("ng=ꦁ r=ꦂ h=ꦃ"),
        virama="꧀",
        medials=_pairs("r=ꦿ y=ꦾ"),
        cluster_re="ꦽ",
        syllables=_pairs("r=ꦉ l=ꦊ"),
        digits="꧐꧑꧒꧓꧔꧕꧖꧗꧘꧙",
        number_mark="꧇",
        punctuation=_pairs(",=꧈ .=꧉"),
    ),
    "bali": Spelling(
        letters=_pairs(
            "h=ᬳ n=ᬦ c=ᬘ r=ᬭ k=ᬓ d=ᬤ t=ᬢ s=ᬲ w=ᬯ l=ᬮ p=ᬧ dh=ᬥ j=ᬚ y=ᬬ ny=ᬜ m=ᬫ g=ᬕ b=ᬩ "
            "th=ᬣ ng=ᬗ f=ᬧ᬴ z=ᬚ᬴ kh=ᬓ᬴ gh=ᬕ᬴ dz=ᬤ v=ᬯ"
        ),
        seat="ᬳ",
        signs=_pairs("i=ᬶ u=ᬸ e=ᭂ é=ᬾ o=ᭀ"),
        capitals=_pairs("a=ᬅ i=ᬇ u=ᬉ é=ᬏ o=ᬑ"),
        finals=_pairs("ng=ᬂ r=ᬃ h=ᬄ"),
        virama="᭄",
        cluster_re="ᬺ",
        syllables=_pairs("r=ᬋ l=ᬍ"),
        digits="᭐᭑᭒᭓᭔᭕᭖᭗᭘᭙",
        punctuation=_pairs(",=᭞ .=᭟"),
    ),
    "lontara": Spelling(
        letters=_pairs(
            "k=ᨀ g=ᨁ ng=ᨂ p=ᨄ b=ᨅ m=ᨆ t=ᨈ d=ᨉ n=ᨊ c=ᨌ j=ᨍ ny=ᨎ y=ᨐ r=ᨑ l=ᨒ w=ᨓ s=ᨔ h=ᨖ "
            "f=ᨄ v=ᨓ z=ᨍ dh=ᨉ th=ᨈ kh=ᨀ gh=ᨁ dz=ᨍ"
        ),
        seat="ᨕ",
        signs=_pairs("i=ᨗ u=ᨘ é=ᨙ o=ᨚ e=ᨛ"),
        prenasal=_pairs("ngk=ᨃ mp=ᨇ nr=ᨋ nc=ᨏ nyc=ᨏ"),
        punctuation=_pairs(",=᨞ .=᨞"),
    ),
    "makasar": Spelling(
        letters=_pairs(
            "k=𑻠 g=𑻡 ng=𑻢 p=𑻣 b=𑻤 m=𑻥 t=𑻦 d=𑻧 n=𑻨 c=𑻩 j=𑻪 ny=𑻫 y=𑻬 r=𑻭 l=𑻮 w=𑻯 s=𑻰 "
            "f=𑻣 v=𑻯 z=𑻪 dh=𑻧 th=𑻦 kh=𑻠 gh=𑻡 dz=𑻪"
        ),
        seat="𑻱",
        signs=_pairs("i=𑻳 u=𑻴 é=𑻵 o=𑻶 e=𑻵"),
        punctuation=_pairs(",=𑻷 .=𑻷"),
        silent=frozenset("h"),
    ),
}


def write(text: str, script: str, *, spaces: bool = True) -> str:
    """Latin ``text`` written in ``script`` (a key of ``SCRIPTS``) by rule.

    Letters the script cannot write, and punctuation other than commas and
    full stops, are kept as they are. With ``spaces=False`` the spaces
    between words are left out, as these scripts are often written by hand.
    """
    spelling = SPELLINGS[script]
    out: list[str] = []
    for token in _TOKENS.finditer(text):
        kind, value = token.lastgroup, token.group()
        if kind == "word":
            out.append(_write_word(value, spelling))
        elif kind == "number":
            out.append(_write_number(value, spelling))
        elif kind == "space":
            out.append(value if spaces else "")
        else:
            out.append(spelling.punctuation.get(value, value))
    return "".join(out)


def _write_number(number: str, spelling: Spelling) -> str:
    if not spelling.digits:
        return number
    written = "".join(spelling.digits[int(c)] if c.isdigit() else c for c in number)
    return spelling.number_mark + written + spelling.number_mark


def _units(word: str) -> list[str]:
    """Consonants (a digraph such as ng as one) and vowels of a lower case word."""
    units: list[str] = []
    index = 0
    while index < len(word):
        step = 2 if word[index : index + 2] in _DIGRAPHS else 1
        units.append(word[index : index + step])
        index += step
    return units


def _split(cluster: list[str]) -> int:
    """Where the consonants that start the next syllable begin, in a cluster between vowels."""
    last = len(cluster) - 1
    if last >= 1 and cluster[last] in ("r", "l", "y", "w") and cluster[last - 1] not in _CLOSING:
        return last - 1
    return last


def _write_word(word: str, spelling: Spelling) -> str:
    capital = word[:1].isupper()
    units = [u for u in _units(word.lower().translate(_SPELLING)) if u not in spelling.silent]
    out: list[str] = []
    index = 0
    while index < len(units):
        start = index == 0
        end = index
        while end < len(units) and units[end] not in _VOWELS:
            end += 1
        cluster = units[index:end]
        if end == len(units):
            out.append(_coda(cluster, [], spelling, after_vowel=not start))
            break
        split = 0 if start else _split(cluster) if cluster else 0
        coda, onset = cluster[:split], cluster[split:]
        if spelling.virama:
            out.append(_coda(coda, onset, spelling, after_vowel=not start))
        elif coda and onset and coda[-1] in _NASALS:
            onset = [coda[-1], *onset]  # Lontara may write the nasal with the consonant
        before = "" if start or cluster else units[index - 1]
        out.append(_syllable(onset, units[end], spelling, start and capital, before))
        index = end + 1
    return "".join(out)


def _letter(unit: str, spelling: Spelling) -> str:
    return spelling.letters.get(unit, unit)


def _coda(coda: list[str], onset: list[str], spelling: Spelling, *, after_vowel: bool) -> str:
    """Consonants that close a syllable: a final sign where the script has one, else a virama.

    Lontara and Makasar have neither, so these consonants are not written.
    """
    if not spelling.virama:
        return ""
    out: list[str] = []
    for position, unit in enumerate(coda):
        following = [*coda, *onset, ""][position + 1]
        if position == 0 and after_vowel and unit in spelling.finals:
            out.append(spelling.finals[unit])
        elif unit == "n" and following in ("c", "j"):
            out.append(_letter("ny", spelling) + spelling.virama)  # written nya, read n
        else:
            out.append(_letter(unit, spelling) + spelling.virama)
    return "".join(out)


def _syllable(onset: list[str], vowel: str, spelling: Spelling, capital: bool, before: str) -> str:
    """The consonants that start a syllable, and its vowel."""
    sign = spelling.signs.get(vowel, "")
    if not onset:
        if capital and vowel in spelling.capitals:
            return spelling.capitals[vowel]  # a name that starts with a vowel
        glide = {"i": "y", "u": "w"}.get(before)
        return (_letter(glide, spelling) if glide else spelling.seat) + sign
    if not spelling.virama:
        # Open syllables only: a nasal and the consonant after it may share a
        # letter (mpa, nra); otherwise one consonant is written.
        joined = "".join(onset[:2])
        if joined in spelling.prenasal:
            return spelling.prenasal[joined] + sign
        consonant = onset[1] if onset[0] in _NASALS and len(onset) > 1 else onset[0]
        return _letter(consonant, spelling) + sign
    if len(onset) == 1 and vowel == "e" and onset[0] in spelling.syllables:
        return spelling.syllables[onset[0]]
    out = [_letter(onset[0], spelling)]
    for position, unit in enumerate(onset[1:], 1):
        last = position == len(onset) - 1
        if last and unit == "r" and vowel == "e" and spelling.cluster_re:
            return "".join(out) + spelling.cluster_re
        if unit in spelling.medials:
            out.append(spelling.medials[unit])
        else:
            out.append(spelling.virama + _letter(unit, spelling))
    return "".join(out) + sign
