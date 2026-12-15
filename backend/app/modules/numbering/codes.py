"""Pure helpers for admission numbers: code shapes and how numbers are assembled.

Codes are letters only, so they never run into the two-digit year or the serial.
"""

from __future__ import annotations

import re
import string
import unicodedata
from typing import Iterator, Optional

INSTITUTION_CODE_MAX = 6
BRANCH_CODE_MAX = 3
UNIT_CODE_MAX = 4
SERIAL_WIDTH = 4

# Code given to university students admitted before they had a school or faculty.
GENERAL_UNIT = ("GEN", "General Studies")

# The system list of university schools and faculties (code, English name).
SYSTEM_UNITS: tuple[tuple[str, str], ...] = (
    ("ENG", "Engineering"),
    ("MKT", "Marketing"),
    ("BUS", "Business Administration"),
    ("ACC", "Accounting"),
    ("ECO", "Economics"),
    ("FIN", "Finance and Banking"),
    ("LAW", "Law"),
    ("MED", "Medicine"),
    ("NUR", "Nursing"),
    ("PHA", "Pharmacy"),
    ("HSC", "Health Sciences"),
    ("SCI", "Science"),
    ("CSC", "Computer Science"),
    ("ARC", "Architecture"),
    ("AGR", "Agriculture"),
    ("EDU", "Education"),
    ("ART", "Arts"),
    ("HUM", "Humanities"),
    ("SSC", "Social Sciences"),
    ("JMC", "Journalism and Mass Communication"),
    ("TOU", "Tourism and Hospitality"),
    GENERAL_UNIT,
)

_SKIP = {
    "a", "au", "aux", "and", "d", "de", "des", "du", "et", "l", "la", "le", "les",
    "of", "the", "en", "for", "pour", "sur", "school", "faculty", "faculte", "ecole",
    "department", "departement", "campus", "branch",
}
_LETTERS = re.compile(r"^[A-Z]+$")
_UNIVERSITY_TYPES = {"HIGHER_EDUCATION", "UNIVERSITY"}


def is_university(type_code: Optional[str]) -> bool:
    code = (type_code or "").strip().upper().replace("-", "_").replace(" ", "_")
    return code in _UNIVERSITY_TYPES


def _words(name: str) -> list[str]:
    ascii_name = unicodedata.normalize("NFKD", name or "").encode("ascii", "ignore").decode()
    return [word.upper() for word in re.split(r"[^A-Za-z]+", ascii_name) if word]


def _significant(name: str) -> list[str]:
    words = _words(name)
    kept = [word for word in words if word.lower() not in _SKIP]
    return kept or words


def clean_code(value: Optional[str], max_length: int) -> Optional[str]:
    """Upper-case letters only, at most max_length; None if the value does not fit."""
    text = (value or "").strip().upper()
    if not text or len(text) > max_length or not _LETTERS.fullmatch(text):
        return None
    return text


def institution_letters(school_code: Optional[str], school_name: Optional[str]) -> str:
    """TS from TS-0005; otherwise the initials of the name."""
    head = (school_code or "").split("-", 1)[0]
    letters = "".join(ch for ch in head.upper() if ch in string.ascii_uppercase)
    if not letters:
        letters = "".join(word[0] for word in _significant(school_name or ""))
    return (letters or "SCH")[: INSTITUTION_CODE_MAX - 1]


def institution_code_candidates(base: str) -> Iterator[str]:
    """TS, then TSA, TSB, ... then TSAA, ..."""
    base = base[: INSTITUTION_CODE_MAX - 1] or "SCH"
    yield base
    for letter in string.ascii_uppercase:
        yield (base + letter)[:INSTITUTION_CODE_MAX]
    for first in string.ascii_uppercase:
        for second in string.ascii_uppercase:
            yield (base[: INSTITUTION_CODE_MAX - 2] + first + second)


def branch_code_candidates(name: str) -> Iterator[str]:
    """Kumba -> K, then KU, KUM, then K + another letter."""
    words = _significant(name) or ["B"]
    first = words[0]
    seen: set[str] = set()

    def fresh(code: str):
        if code and code not in seen:
            seen.add(code)
            return True
        return False

    for code in (
        first[:1],
        first[:2],
        "".join(word[0] for word in words)[:BRANCH_CODE_MAX],
        first[:3],
    ):
        if fresh(code):
            yield code
    for letter in string.ascii_uppercase:
        if fresh(first[:1] + letter):
            yield first[:1] + letter
    for a in string.ascii_uppercase:
        for b in string.ascii_uppercase:
            if fresh(first[:1] + a + b):
                yield first[:1] + a + b


def unit_code_candidates(name: str) -> Iterator[str]:
    """Health Sciences -> HSE; Engineering -> ENG; clashes change the last letter."""
    words = _significant(name) or ["U"]
    if len(words) == 1:
        base = words[0][:3]
    else:
        base = "".join(word[0] for word in words)[:3]
        if len(base) < 3:
            base = (base + words[0][1:])[:3]
    base = base.ljust(3, "X")
    yield base
    for letter in string.ascii_uppercase:
        if base[:2] + letter != base:
            yield base[:2] + letter
    for a in string.ascii_uppercase:
        for b in string.ascii_uppercase:
            yield base[:1] + a + b


def year_code_from(academic_year: Optional[str]) -> Optional[str]:
    """26 for 2026-2027."""
    text = (academic_year or "").strip()
    if re.fullmatch(r"\d{4}-\d{4}", text) is None:
        return None
    return text[2:4]


def academic_year_on(moment) -> str:
    """The academic year a date falls in; years start in September."""
    start = moment.year if moment.month >= 9 else moment.year - 1
    return f"{start}-{start + 1}"


def compose(
    institution: str,
    year: str,
    serial: int,
    branch: Optional[str] = None,
    unit: Optional[str] = None,
) -> str:
    """TS + K + 26 + ENG + 0001 -> TSK26ENG0001. Serials past 9999 widen."""
    return f"{institution}{branch or ''}{year}{unit or ''}{serial:0{SERIAL_WIDTH}d}"
