"""The five fields (computer science, BCA, law, mechanical, business administration) and what a job asks for: which field a job belongs
to, how many years of experience it wants, and which degrees it names. The word lists are in config.toml ([topics]).

One job may belong to two fields: most software jobs are open to B.Tech and to BCA graduates."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

_ANY_DEGREE = (r"|any (?:graduate|graduation|degree|discipline|stream)|graduates? (?:in|from|of) any (?:discipline|stream|field)")

# How ads write each degree. Read only in a job's own text, never in a title.
DEGREES = {
    "cs": r"b\.? ?tech|b\.? ?e\.?(?= ?[/,(]| in | or | degree)|m\.? ?tech|computer science|computer engineering|information technology degree"
          r"|computers? and information",
    "bca": r"b\.? ?c\.? ?a|m\.? ?c\.? ?a|bachelor'?s?(?: degree)? (?:of|in) computer applications?|b\.? ?sc\.? ?(?:in )?\(?(?:cs|it|computers?|computer science)"
           + _ANY_DEGREE,
    "law": r"ll\.? ?b|ll\.m|law degree|degree in law|bachelor'?s?(?: degree)? (?:of|in) laws?|law graduates?|qualified lawyer|bar council",
    "mechanical": r"mechanical engineering|mechanical engineer|(?:b\.? ?tech|b\.? ?e\.?|degree|diploma|bachelor'?s?)[^.;]{0,40}\bmechanical"
                  r"|production engineering|automobile engineering|automotive engineering|industrial engineering|mechatronics",
    "bba": r"b\.? ?b\.? ?a|m\.? ?b\.? ?a|b\.? ?b\.? ?m|b\.? ?m\.? ?s|pgdm|b\.? ?com|bachelor'?s?(?: degree)? (?:of|in) (?:business|commerce|management)[\w ]*"
           r"|(?:degree|graduates?|graduation) in (?:business|commerce|management|marketing|finance)" + _ANY_DEGREE,
}
_DEGREES = {name: re.compile(rf"(?<![\w.])(?:{words})(?!\w)", re.I) for name, words in DEGREES.items()}

_NUMBERS = {w: str(n) for n, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve".split())}
_WORDS = re.compile(rf"\b({'|'.join(_NUMBERS)})\b(?:\s*\(\d+\))?", re.I)
_N = r"(\d{1,2})(?:\.\d)?"
_UNIT = r"\+?\s*(?:years?|yrs?)\b\.?(?!\s*(?:old|of age|degree|program|course|contract|warranty|bond|ago|in a row|full[- ]time (?:degree|program)))"
_RANGE = re.compile(rf"(?<![\d.]){_N}\s*\+?\s*(?:years?|yrs?)?\s*(?:-|–|—|to|and)\s*{_N}\s*{_UNIT}", re.I)
_SINGLE = re.compile(rf"(?<![\d.\-–]){_N}\s*{_UNIT}", re.I)
_UP_TO = re.compile(r"(?:up ?to|less than|maximum(?: of)?|max\.?|not more than|under|below|within|<)\s*$", re.I)
# "Over 25 years of experience in the market" is about the employer.
_ABOUT_US = re.compile(r"(?:for (?:over|more than|nearly|almost)|we have|with (?:over|more than|nearly|almost)|our|history|heritage|founded|since|past|last)\s*(?:the\s*)?(?:past\s*|last\s*)?$", re.I)
_MONTHS = re.compile(r"\b\d{1,2}\s*(?:-|–|to)\s*\d{1,2}\s*months?\b[^.;]{0,30}experience", re.I)
_FRESHER = re.compile(r"(?<!\w)(?:freshers?|fresh graduates?|recent graduates?|new graduates?|entry[- ]level|no (?:prior |previous )?(?:work )?experience"
                      r"|202[67] (?:batch|pass ?outs?|graduates?)|batch (?:of )?202[67]|campus hir\w+|graduate (?:program\w*|trainee))(?!\w)", re.I)
_NOT_FRESHER = re.compile(r"(?:not|no) (?:for |open to |suitable for )?freshers?", re.I)
MOST_YEARS = 20   # more than this is a company's age, not a demand


def years_asked(text: str) -> int | None:
    """How many years of experience an ad asks for at least: "2-5 years" is 2, "3+ years of Java and 1+ year of
    AWS" is 3 (all of it is wanted). 0 when it says freshers are welcome; None when it doesn't say."""
    text = _WORDS.sub(lambda m: _NUMBERS[m[1].lower()], text)
    found, taken = [], []
    for m in _RANGE.finditer(text):
        low, high = int(m[1]), int(m[2])
        if low <= high <= MOST_YEARS:
            taken.append(m.span())
            if _is_demand(text, m.start(), m.end()):
                found.append(low)
    for m in _SINGLE.finditer(text):
        if any(a <= m.start() < b for a, b in taken) or int(m[1]) > MOST_YEARS or not _is_demand(text, m.start(), m.end()):
            continue
        found.append(0 if _UP_TO.search(text[max(0, m.start() - 20):m.start()]) else int(m[1]))
    if found:
        return max(found)
    if _MONTHS.search(text) or (_FRESHER.search(text) and not _NOT_FRESHER.search(text)):
        return 0
    return None


def _is_demand(text: str, start: int, end: int) -> bool:
    if _ABOUT_US.search(text[max(0, start - 30):start]):
        return False
    around = text[max(0, start - 60):end + 90]
    return bool(re.search(r"experien|exp\b|exp\.|practi[cs]e|pqe|post[- ]qualification|hands[- ]on|working (?:with|in|as)|track record|background in", around, re.I))


def degrees_named(text: str) -> list[str]:
    return [name for name, words in _DEGREES.items() if words.search(text)]


@dataclass
class Topic:
    """One field, with its own words, its own page of open jobs and its own alert channel."""

    name: str                # cs, bca, law, mechanical, bba
    label: str
    words: list[str]
    avoid: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        from .config import keyword_regex
        self._words, self._avoid = keyword_regex(self.words), keyword_regex(self.avoid)

    def fits(self, title: str) -> bool:
        """`title` folded (config.fold)."""
        return bool(self._words and self._words.search(title)) and not (self._avoid and self._avoid.search(title))


def topics_of(title: str, topics: dict[str, Topic], open_title: re.Pattern[str] | None = None, degrees: str | None = None) -> list[str]:
    """The fields a job belongs to, from its folded title. `degrees`: those its own text names ("cs law"), None if nobody read it.
    An open title ("Graduate Engineer Trainee", "Apprentice") says no field, so the named degrees decide."""
    found = [name for name, t in topics.items() if t.fits(title)]
    named = (degrees or "").split()
    if named and open_title and open_title.search(title) and not (set(found) & {"law"}):
        agreed = [n for n in topics if n in named and (n in found or not found or n in ("bca", "bba"))]
        return agreed or found
    if "cs" in found and "bca" in named and "bca" in topics and "bca" not in found:
        found.append("bca")
    return found
