"""Job lists that other people keep in public GitHub repositories and update every day (JSON, CSV, SQLite or the
tables of a README). They hold jobs of Naukri, LinkedIn, Indeed, Foundit, Internshala and others, which we never visit
ourselves. Only the file on raw.githubusercontent.com is read: a job's link is output, never a request target, so town,
date and years of experience must come from the list or from the link's own words. What names no town stays out."""

from __future__ import annotations

import csv
import html
import io
import json
import re
import sqlite3
from collections.abc import Iterator
from datetime import date, datetime, timedelta, timezone
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from .alert_text import is_junior
from .config import Company, fold
from .fields import years_asked
from .http import FetchError, request
from .models import Job

RAW = "https://raw.githubusercontent.com/{repo}/HEAD/{path}"
MAX_FILE = 60_000_000
MOST_DAYS = 30      # these lists rarely notice that a job is gone, so older ones stay out
STALE_DAYS = 5      # a list without anything newer is no longer kept up
UNSEEN_DAYS = 3     # a list that says when it last saw a job: gone if that is longer ago than for the others

# The names these lists use for the same thing, the best one first. `columns` in config.toml overrides them.
_NAMES = {
    "title": ("title", "job_title", "role", "position", "job title"),
    "employer": ("company", "company_name", "employer", "organization"),
    "place": ("location", "location_raw", "locations", "place", "city", "cities"),
    "link": ("url", "apply_url", "job_url", "link", "applylink", "apply", "direct apply", "links", "", "role", "title"),
    "posted": ("posted", "posted_at", "date_posted", "postedat", "posted_or_email_date", "posted_days", "added", "dateadded"),
    "seen": ("first_seen", "first_seen_at", "first_discovered_at", "first_seen_ist"),
    "last": ("last_seen", "last_seen_at", "last_verified_at"),
    "years": ("years_min", "experience", "experience_text", "exp", "exp_min"),
    "kind": ("type", "kind", "job_type", "employment_type"),
}
# Naukri writes town, years and day into its links: job-listings-hr-executive-acme-pune-0-to-1-years-301226001234
_NAUKRI = re.compile(r"naukri\.com/job-listings-(.+)-(\d{1,2})-to-(\d{1,2})-years-(\d\d)(\d\d)(\d\d)\d+")
_NOT_A_JOB_HERE = re.compile(r"\bintern(?:ship)?s?\b|part.?time|\bexpired\b|\bclosed\b", re.I)
_MONTHS = {m: n for n, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split(), 1)}


def _plain(x: object) -> str:
    """A cell as plain words: no Markdown, no pictures, no line breaks."""
    text = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", "" if x is None else str(x).replace("\\|", "|"))
    return " ".join(re.sub(r"[*_`🆕🌍🔥]|<[^>]+>", " ", html.unescape(text)).split())


def _place(x: object) -> str:
    if isinstance(x, dict):
        x = x.get("name")
    return ", ".join(p for p in map(_place, x) if p) if isinstance(x, list) else _plain(x)


def day_of(value: object, today: date) -> date | None:
    """The day of "2026-12-30T07:05Z", "30 Dec 2026", "Dec 30", "today", "3d", "2 days ago" or 3 (days ago)."""
    text = _plain(value).lower()
    if m := re.match(r"(20\d\d)-(\d\d)-(\d\d)", text):
        parts = int(m[1]), int(m[2]), int(m[3])
    elif text in ("today", "just now", "new") or re.fullmatch(r"\d+ ?(?:h|hours?|m|min|minutes?)(?: ago)?", text):
        return today
    elif text == "yesterday":
        return today - timedelta(days=1)
    elif m := re.fullmatch(r"(\d{1,3})(?: ?d| days?)?(?: ago)?", text):
        return today - timedelta(days=int(m[1]))
    elif (m := re.fullmatch(r"(\d{1,2}) ([a-z]{3})[a-z]*\.?,?(?: (20\d\d))?", text)) and m[2] in _MONTHS:
        parts = int(m[3] or 0), _MONTHS[m[2]], int(m[1])
    elif (m := re.fullmatch(r"([a-z]{3})[a-z]*\.? (\d{1,2}),?(?: (20\d\d))?", text)) and m[1] in _MONTHS:
        parts = int(m[3] or 0), _MONTHS[m[1]], int(m[2])
    else:
        return None
    try:
        found = date(parts[0] or today.year, *parts[1:])
        return found.replace(year=found.year - 1) if not parts[0] and found > today + timedelta(days=1) else found
    except ValueError:
        return None


def _tables(text: str, section: str) -> Iterator[dict]:
    """The rows of a README's tables; with `section` only those under headings that contain these words."""
    cols, inside = [], not section
    for line in text.splitlines():
        if line.startswith("#"):
            inside = not section or section.lower() in line.lower()
        if not line.startswith("|"):
            cols = []
            continue
        cells = [x.strip() for x in re.split(r"(?<!\\)\|", re.sub(r"\|\s*$", "", line.strip()[1:]))]
        if set("".join(cells)) <= set("-: "):
            continue
        if not cols:
            cols = [_plain(x).lower() for x in cells]
        elif inside:
            yield dict(zip(cols, cells, strict=False))


def _rows(c: Company, data: bytes) -> Iterator[dict]:
    path = c.require("path").lower()
    if path.endswith((".db", ".sqlite", ".sqlite3")):
        db = sqlite3.connect(":memory:")
        try:
            db.deserialize(data)
            db.execute("PRAGMA trusted_schema = OFF")
            table = str(c.require("table"))
            if not re.fullmatch(r"\w+", table) or not db.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", (table,)).fetchone():
                raise FetchError(f"No table {table!r} in {path}")
            db.row_factory = sqlite3.Row
            yield from (dict(r) for r in db.execute(f'SELECT * FROM "{table}"'))
        except sqlite3.Error as error:
            raise FetchError(f"Unreadable database: {error}") from error
        finally:
            db.close()
        return
    text = data.decode("utf-8-sig", "replace")
    if path.endswith(".csv"):
        yield from csv.DictReader(io.StringIO(text))
    elif path.endswith(".json"):
        try:
            rows = json.loads(text)
        except ValueError as error:
            raise FetchError("The list is not valid JSON") from error
        if isinstance(rows, dict):
            rows = rows.get(str(c.options.get("key") or "jobs"))
        if not isinstance(rows, list):
            raise FetchError("The list has moved inside its file")
        yield from (r for r in rows if isinstance(r, dict))
    else:
        yield from _tables(text, str(c.options.get("section") or ""))


def _link(cell: object) -> str:
    """The web address in a cell, without its tracking marks."""
    m = re.search(r"\]\((https?://[^)\s]+)\)", str(cell or "")) or re.match(r"\s*(https?://\S+)", str(cell or ""))
    if not m:
        return ""
    p = urlsplit(html.unescape(m[1]))
    kept = [(k, v) for k, v in parse_qsl(p.query, keep_blank_values=True) if not re.match(r"utm_|ref$|src$|trk|refId", k)]
    return urlunsplit((p.scheme, p.netloc, p.path, urlencode(kept), "")) if p.netloc and not re.search(r"[<>\"'\s|]", p.path) else ""


def github_list(c: Company) -> list[Job]:
    """One list. Options: `repo`, `path`; `table` (database), `key` (JSON), `section` (README); `columns` for unusual names;
    `only` and `skip`: words the row's link or source must or must not have; `most_years`: what the whole list asks for."""
    repo, path, today = c.require("repo"), c.require("path"), datetime.now(timezone.utc).date()
    names = _NAMES | {k: (str(v).lower(),) for k, v in (c.options.get("columns") or {}).items()}
    only, skip = (re.compile(str(c.options[k]), re.I) if c.options.get(k) else None for k in ("only", "skip"))
    found: list[tuple[Job, date, date | None]] = []
    rows = 0
    for raw in _rows(c, request(RAW.format(repo=repo, path=path), max_bytes=MAX_FILE, timeout=90)):
        rows += 1
        row = {str(k).strip().lower(): v for k, v in raw.items() if k is not None}
        first = lambda what, row=row: next((row[n] for n in names[what] if row.get(n) not in (None, "", [])), "")   # noqa: E731
        link = next((x for n in names["link"] if (x := _link(row.get(n)))), "")
        about = f"{link} {row.get('source') or row.get('site') or row.get('platform') or ''}"
        if not link or (only and not only.search(about)) or (skip and skip.search(about)):
            continue
        if _NOT_A_JOB_HERE.search(f"{_plain(first('kind'))} {row.get('status') or ''}"):
            continue
        if str(row.get("closed") or "").lower() not in ("", "false", "0", "no"):       # the day it was closed
            continue
        title, employer, place = _plain(first("title")), _place(first("employer")), _place(first("place"))
        asked = first("years")
        asked = asked.get("min") if isinstance(asked, dict) else asked
        years = int(float(asked)) if re.fullmatch(r"\d+(?:\.\d+)?", str(asked)) else years_asked(f"{_plain(asked)} experience") if asked else None
        day = day_of(first("posted"), today) or day_of(first("seen"), today)
        if m := _NAUKRI.search(link):
            years, day = int(m[2]), day_of(f"20{m[6]}-{m[5]}-{m[4]}", today) or day
            words = f" {m[1].replace('-', ' ')} "
            place = place or ", ".join(dict.fromkeys(t.title() for t in c.filters.places_in(words) if fold(t).strip() != "india")) or ("Remote" if " remote " in words else "")
        if not title or not employer or not place or day is None or day > today + timedelta(days=1):
            continue
        if "india" not in place.lower() and c.options.get("only_india", True):
            place += ", India"
        found.append((Job(link, title, link, place, posted=day.isoformat(), board_posted=day.isoformat(), employer=employer,
                          years=years if years is not None else c.options.get("most_years")), day, day_of(first("last"), today)))
    if not found:
        raise FetchError(f"None of the {rows} rows of {repo} could be read")
    newest, last = max(day for _, day, _ in found), max((x for *_, x in found if x), default=None)
    if today - newest > timedelta(days=STALE_DAYS):
        raise FetchError(f"{repo} has nothing newer than {newest}: no longer kept up")
    jobs: dict[str, Job] = {}
    for job, day, seen in found:
        gone = seen is not None and last is not None and last - seen > timedelta(days=UNSEEN_DAYS)
        if today - day > timedelta(days=MOST_DAYS) or gone:
            continue
        if job.years is not None and job.years > c.filters.max_years and not is_junior(job.title):
            continue
        jobs.setdefault(job.id, job)
    return list(jobs.values())
