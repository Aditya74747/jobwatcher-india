"""Career sites of Indian employers and Indian law job lists: Infosys, Zoho Recruit, and six law sources.

Where the list itself gives a job's text or its years of experience, `listed_text` hands it to job_text.py, so no page is opened for it."""

from __future__ import annotations

import html as html_lib
import json
import re
import threading
from dataclasses import replace
from email.utils import parsedate_to_datetime
from urllib.parse import urljoin, urlparse

from .config import _NO_TOWN, Company, ConfigError, fold
from .http import FetchError, get_json, get_text
from .models import Job


def _plain(text: object) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html_lib.unescape(str(text or "")))).strip()


# --- Infosys: its career site's own list, every open job with place, years and degrees in one answer ---------------

INFOSYS_LIST = "https://intapgateway.infosysapps.com/careersci/search/intapjbsrch/getCareerSearchJobs?sourceId=1,21&searchText=ALL"
INFOSYS_JOB = "https://career.infosys.com/jobdesc?jobReferenceCode={code}&sourceId={source}"


def infosys(c: Company) -> list[Job]:
    """Jobs that ask for more than [experience] max_years stay out at once: the list names the years (1,100 of 1,145 jobs)."""
    rows = get_json(INFOSYS_LIST)
    if not isinstance(rows, list) or not rows or not isinstance(rows[0], dict) or "referenceCode" not in rows[0]:
        raise FetchError("Infosys answered without its job list")
    jobs = []
    for r in rows:
        code, title = str(r.get("referenceCode") or ""), _plain(r.get("postingTitle") or r.get("roleDesignation"))
        try:
            low = int(r.get("minExperienceLevel") or 0)
        except ValueError:
            low = 0
        if not code or not title or low > c.filters.max_years:
            continue
        place = ", ".join(p for p in (str(r.get("location") or "").strip().title(), str(r.get("country") or "").strip()) if p)
        text = " . ".join(_plain(r.get(k)) for k in ("educationalRequirement", "postingDescription", "rolesResponsibilities", "technicalRequirement", "additionalResponsibility"))
        jobs.append(Job(id=code, title=title, url=INFOSYS_JOB.format(code=code, source=r.get("sourceId") or 1), location=place,
                        posted=str(r.get("createdOn") or "")[:10], category=f"{low} years of experience. {text}"))
    return jobs


# --- Zoho Recruit: https://<company>.zohorecruit.in/jobs/Careers, all jobs in the page itself ------------------------

def _zoho_input(page: str, name: str) -> object:
    tag = re.search(rf'<input\b[^>]*\bid="{name}"[^>]*>', page)
    value = re.search(r'\bvalue="([^"]*)"', tag[0]) if tag else None
    try:
        return json.loads(html_lib.unescape(value[1])) if value else None
    except ValueError:
        return None


def zoho(c: Company) -> list[Job]:
    url = c.require("url").rstrip("/")
    rows = _zoho_input(get_text(url), "jobs")
    if not isinstance(rows, list):
        raise FetchError(f"No job list in {url}")
    jobs = []
    for r in rows:
        title = _plain(r.get("Posting_Title") or r.get("Job_Opening_Name"))
        if not r.get("id") or not title or r.get("Publish") is False:
            continue
        place = ", ".join(dict.fromkeys(p for k in ("City", "State", "Country", "Country1") if (p := _plain(r.get(k))) and p.lower() != "none"))
        if r.get("Remote_Job") is True:
            place = f"Remote - {place}" if place else "Remote"
        years = _plain(r.get("Work_Experience"))
        years = "" if years.lower() == "none" else years
        jobs.append(Job(id=str(r["id"]), title=title, url=f"{url}/{r['id']}", location=place, posted=str(r.get("Date_Opened") or "")[:10],
                        category=f"Experience: {years}. {_plain(r.get('Job_Description'))}" if years else ""))
    return jobs


def zoho_text(page: str) -> str:
    """The description on a job's own page, which holds it as JSON inside a script."""
    found = re.search(r"var jobs = JSON\.parse\('((?:[^'\\]|\\.)*)'\)", page, re.S)
    if not found:
        return ""
    raw = re.sub(r"\\(x[0-9a-fA-F]{2}|u[0-9a-fA-F]{4}|.)", lambda m: chr(int(m[1][1:], 16)) if len(m[1]) > 1 else m[1], found[1], flags=re.S)
    try:
        rows = json.loads(raw, strict=False)
    except ValueError:
        return ""
    return " <p> ".join(str(r.get(k) or "") for r in rows[:1] for k in ("Work_Experience", "Job_Description", "Required_Skills", "Requirements"))


# --- Law: lists that hold only law jobs (config: `topic = "law"`) ----------------------------------------------------

# "DSA Legal is looking to hire Senior Associates and Associates in New Delhi"
_HIRES = re.compile(r"^(?P<who>.+?),?\s+(?:is |are )?(?:looking (?:to hire|for)|hiring|seeking)\s+(?:an? )?(?P<what>.+?)(?:\s+(?:in|at|for) (?P<where>[A-Z][^()]*))?$")
# "Team Member Vacancy At Kotak Mahindra Bank Limited [Mumbai; Apply Now]"
_VACANCY = re.compile(r"^(?P<what>.+?)\s+(?:Vacanc(?:y|ies)|Posts?)\s+(?:At|In|With)\s+(?P<who>.+?)(?:\s*\[(?P<where>[^\];]+).*)?$", re.I)
# Both levels are wanted: the junior one counts.
_BOTH = re.compile(r"\bsenior (associates?)\b(?=.*\bassociates?\b)[^A-Za-z]*(?:and |or )?|\s*(?:,|/|&|\band\b|\bor\b)\s*senior associates?\b", re.I)


def law_title(text: str, form: re.Pattern[str]) -> tuple[str, str, str]:
    """(job, employer, place) of a headline; the whole headline if it is written differently."""
    m = form.match(text)
    if not m:
        return text, "", ""
    what = m["what"].strip()
    if re.search(r"(?<!senior )\bassociates?\b", what, re.I):
        what = _BOTH.sub("", what).strip(" ,/&") or what
    return "Multiple vacancies" if what.lower() == "multiple" else what, m["who"].strip(), (m["where"] or "").strip()


def _headlines(url: str, link: str, form: re.Pattern[str]) -> list[Job]:
    jobs: dict[str, Job] = {}
    for href, inner in re.findall(rf'<a\b[^>]*\bhref="({link})"[^>]*>(.*?)</a>', get_text(url), re.S):
        text = _plain(inner)
        address = urljoin(url, html_lib.unescape(href))
        if len(text) < 12 or address in jobs:   # first the picture, then the headline, then the teaser
            continue
        title, employer, place = law_title(text, form)
        jobs[address] = Job(id=urlparse(address).path.rsplit("/", 1)[-1], title=title, url=address, location=place, employer=employer)
    if not jobs:
        raise FetchError(f"No job headlines on {url}")
    return list(jobs.values())


def bar_and_bench(url: str) -> list[Job]:
    return _headlines(url, r'[^"]*/legal-jobs/[^"/?]+', _HIRES)


def livelaw(url: str) -> list[Job]:
    return _headlines(url, r'[^"]*/job-updates/[^"/?]+-\d+', _VACANCY)


# "Legal Associate at GnS Legal [PQE 0-1 Yr; General Corporate]: Apply by Jan 5", "Legal Job: Junior Advocate at Justora Legal, Delhi [Freshers]: Apply Now!"
_POST = re.compile(r"^(?:(?:legal )?job(?: post)?: )?(?P<what>.+?) (?:at|with) (?P<who>.+?)\s*(?:\[(?P<notes>[^\]]*)\])?\s*(?::? ?(?:apply|register)\b.*)?$", re.I)
_NO_JOB = re.compile(r"internship|\bcourses?\b|competition|webinar|call for|fellowship|\d+ .*\bjobs in\b", re.I)


def _posts(url: str, wanted: re.Pattern[str]) -> list[Job]:
    """A blog's feed of its newest posts, jobs among them (`wanted`: in the categories or the title). The teaser names
    town and years; what follows "About" there is about the employer, whose offices are not the job's place."""
    feed = get_text(url)
    items = re.findall(r"<item>(.*?)</item>", feed, re.S)
    if not items:
        raise FetchError(f"No posts in {url}")
    jobs = []
    for item in items:
        def part(tag: str, item: str = item) -> str:
            m = re.search(rf"<{tag}>\s*(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?\s*</{tag}>", item, re.S)
            return _plain(html_lib.unescape(m[1])) if m else ""
        headline, link = part("title"), part("link")
        groups = " | ".join(re.findall(r"<category>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</category>", item, re.S))
        m = _POST.match(headline)
        if not m or not link or _NO_JOB.search(headline) or not wanted.search(f"{groups} | {headline}"):
            continue
        what = m["what"].strip()
        if re.search(r"(?<!senior )\bassociates?\b", what, re.I):
            what = _BOTH.sub("", what).strip(" ,/&") or what
        try:
            day = parsedate_to_datetime(part("pubDate")).isoformat()
        except ValueError:
            day = ""
        teaser = re.split(r"\bAbout (?=the |[A-Z])", part("description"))[0].strip()
        jobs.append(Job(id=urlparse(link).path.strip("/").rsplit("/", 1)[-1], title=what, url=link, employer=m["who"].strip(), posted=day,
                        category=". ".join(x for x in (m["notes"], teaser) if x)))
    return jobs


def lawbhoomi(url: str) -> list[Job]:
    return [j for j in _posts(url, re.compile(r"\bLegal Jobs\b")) if "professor" not in j.title.lower()]


def lexibal(url: str) -> list[Job]:
    return _posts(url, re.compile(r"\| legal job: ", re.I))


def king_stubb(url: str) -> list[Job]:
    """One page with every vacancy: title, years after the degree ("PQE"), what to do, and the town at the end."""
    page = get_text(url)
    jobs = []
    for block in re.split(r'<div id="_toggle-[\w-]+" class="oxy-toggle', page)[1:]:
        title = re.search(r"<h3\b[^>]*>(.*?)</h3>", block, re.S)
        spans = [t for s in re.findall(r"<span\b[^>]*>([^<]*)</span>", block) if (t := _plain(s))]
        years = re.search(r"\(Years of Experience\)\s*-\s*([\d+ –-]*)", _plain(block))
        if not title or not _plain(title[1]) or not spans:
            continue
        name, place = _plain(title[1]), spans[-1]
        jobs.append(Job(id=re.sub(r"\W+", "-", f"{name} {place}".lower()).strip("-"), title=name, url=url, location=place,
                        category=f"{years[1].strip()} years of experience" if years and years[1].strip() else "Experience not stated"))
    if not jobs and "Vacancies" not in page:
        raise FetchError(f"No vacancies on {url}")
    return jobs


def elp(url: str) -> list[Job]:
    """Economic Laws Practice: each opening has a button "View Job", its address names the job and the town."""
    found = dict.fromkeys(re.findall(r'href="([^"]*/current-openings/[^"/]+/?)"', get_text(url)))
    if not found:
        raise FetchError(f"No openings on {url}")
    return [Job(id=slug, title=slug.replace("-", " ").title(), url=urljoin(url, link)) for link in found if (slug := link.rstrip("/").rsplit("/", 1)[-1])]


LAW_SITES = {"barandbench": bar_and_bench, "livelaw": livelaw, "kingstubb": king_stubb, "elp": elp, "lawbhoomi": lawbhoomi, "lexibal": lexibal}


def law_jobs(c: Company) -> list[Job]:
    form = str(c.options.get("format") or "")
    if form not in LAW_SITES:
        raise ConfigError(f'Company "{c.name}": format is one of {", ".join(LAW_SITES)}')
    jobs = LAW_SITES[form](c.require("url"))
    out = []
    for j in jobs:
        # The employer's name often holds the town ("Legislative Department, New Delhi"). A state alone says too little: then the job's page is read.
        places = [p for p in (c.filters.town_in(j.title), c.filters.town_in(j.employer)) if p and not _NO_TOWN.fullmatch(fold(p).strip())]
        if form in ("lawbhoomi", "lexibal"):   # the teaser may name several towns
            places = [", ".join(dict.fromkeys(towns)) + ", India"] if (towns := [p for p in c.filters.places_in(j.category) if not _NO_TOWN.fullmatch(fold(p).strip())]) else places
        out.append(replace(j, location=j.location or (places[0] if places else "")))
    return out


# --- Employers that list their jobs on their own page (config: `link_pattern`) ---------------------------------------

_BUTTON = re.compile(r"(?:apply(?: now| here)?|know more|(?:view|learn|read|more|see)(?: more| details?| job| role)?)\W*", re.I)
_CODE = re.compile(r"[-_](?:[a-z]{2}-?)?\d+/?$", re.I)


_MAX_PAGES = 20   # of one employer's own list


def own_page(c: Company) -> list[Job]:
    """Each link that matches `link_pattern` is a job. Its title is the link's text, part `title_part` of it (0 is the
    first) where the link is a whole card. A link that only says "Apply now" is named by the heading before it if the
    address holds a mere number, else by its address. `location` is the place of jobs whose card names none. A list on several
    pages has `{page}` in its address: read until a page shows nothing new (at most `_MAX_PAGES`)."""
    url, jobs = c.require("url"), {}
    for number in range(1, _MAX_PAGES + 1):
        new = {k: v for k, v in _linked_jobs(c, url.replace("{page}", str(number))).items() if k not in jobs}
        jobs |= new
        if not new or "{page}" not in url:
            break
    if not jobs:
        raise FetchError(f"No job links on {url}")
    return list(jobs.values())


def _linked_jobs(c: Company, url: str) -> dict[str, Job]:
    pattern, part, jobs = re.compile(c.require("link_pattern")), int(c.options.get("title_part") or 0), {}
    page = re.sub(r"<(script|style)\b.*?</\1>", " ", get_text(url), flags=re.S | re.I)
    for m in re.finditer(r"<a\b[^>]*?\bhref=[\"']([^\"'#]+)[\"'][^>]*>(.*?)</a>", page, re.S | re.I):
        address = urljoin(url, html_lib.unescape(m[1]).strip())
        if not pattern.search(address) or address in jobs:
            continue
        texts = [x for piece in re.split(r"<[^>]+>", m[2]) if (x := _plain(piece))]
        name = urlparse(address).path.rstrip("/").rsplit("/", 1)[-1]
        if texts and not _BUTTON.fullmatch(texts[0]):
            title = texts[min(part, len(texts) - 1)]
        elif "=" in address or not re.search(r"[a-z]{3}", name):
            heads = re.findall(r"<h[1-6]\b[^>]*>(.*?)</h[1-6]>", page[max(0, m.start() - 20_000):m.start()], re.S | re.I)
            title = _plain(heads[-1]) if heads else ""
        else:
            title = _CODE.sub("", name).replace("-", " ").strip().title()
        if not title:
            continue
        towns = [p for p in c.filters.places_in(" , ".join(texts)) if not _NO_TOWN.fullmatch(fold(p).strip())]
        place = ", ".join(dict.fromkeys(towns)) + ", India" if towns else str(c.options.get("location") or "")
        jobs[address] = Job(id=re.sub(r"^https?://[^/]+", "", address).strip("/"), title=title, url=address, location=place)
    return jobs


# --- What a list says about a job already ------------------------------------------------------------------------------

_LISTS = {"infosys": infosys, "zoho": zoho, "law_jobs": law_jobs}
_texts: dict[str, dict[str, str]] = {}   # this run's lists, read once more at most when open jobs are judged
_lock = threading.Lock()


def listed_text(c: Company, job: Job) -> str:
    """The text the company's list gives for this job, "" if it gives none."""
    if job.category or c.type not in _LISTS:
        return job.category
    if c.type == "law_jobs" and c.options.get("format") != "kingstubb":
        return ""
    with _lock:
        if c.name not in _texts:
            _texts[c.name] = {j.id: j.category for j in _LISTS[c.type](c)}
    return _texts[c.name].get(job.id, "")
