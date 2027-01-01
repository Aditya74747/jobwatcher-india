"""Free published snapshots. A listing URL is output data, never a request target."""

import hashlib
import io
import re
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from urllib.parse import urlsplit

from . import http
from .alert_text import is_junior
from .config import Company
from .fields import degrees_named, years_asked
from .http import FetchError
from .models import Job

DACH = "https://raw.githubusercontent.com/heynish/werkstudent-praktikum-jobs/main/jobs.json"
LEVEL = "https://raw.githubusercontent.com/finalburner/ai-jobs-list/main/README.md"
STAPPLY = "https://storage.stapply.ai/jobs/v1/"
PLATFORMS = {"amazon", "rexx", "coveto", "onapply", "breezy", "bite"}
# Hiring systems we can't visit (Darwinbox, Keka, Workable) or have no reader for: only their Indian rows in this dataset are read.
INDIAN_PLATFORMS = {"darwinbox", "keka", "avature", "bamboohr", "career_site", "cornerstone", "jazzhr", "rippling", "talentbrew", "taleo_enterprise", "workable",
                    "apple", "brassring", "comeet", "dayforce", "gem", "jobvite", "meta", "paradox", "pinpoint", "recruiterbox", "recruiterflow", "taleo",
                    "tesla", "ukg", "ycombinator", "zoho_recruit"}
# These name no day for some or all of their jobs. A job that is new in such a file counts as new: the file comes once a day.
UNDATED = {"brassring", "comeet", "jobvite", "meta", "recruiterbox", "tesla", "ycombinator"}
INDIAN_DAYS = 90   # an ad older than this is hardly still open
MAX_FILE = 25_000_000
MAX_WORLD_FILE = 200_000_000   # the files of the systems above hold jobs of the whole world (Workable: 111 MB)


def reads_india(company: Company) -> bool:
    """Is this a file of which only the Indian rows are read? (Amazon's has a second reader, for Europe.)"""
    platform = company.options.get("platform")
    return company.type == "ats_index" and (platform in INDIAN_PLATFORMS or platform == "amazon" and company.options.get("country") == "in")


def _time(value: str) -> datetime:
    try:
        stamp = datetime.fromisoformat(value.replace(" UTC", "+00:00"))
    except (AttributeError, ValueError, TypeError) as exc:
        raise FetchError("Missing or invalid index timestamp") from exc
    if stamp.tzinfo is None:
        raise FetchError("Missing index time zone")
    return stamp.astimezone(timezone.utc)


def _text(x: object) -> str:
    return " ".join(x.split()) if isinstance(x, str) else ""


@dataclass
class Snapshot:
    stamp: datetime
    previous: str
    hours: int
    now: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    jobs: list[Job] = field(default_factory=list)
    history: list[Job] = field(default_factory=list)
    invalid: int = 0
    coverage: str = ""

    def __post_init__(self):
        if not -timedelta(minutes=5) <= self.now - self.stamp <= timedelta(hours=self.hours):
            raise FetchError("Stale or future-dated dataset")
        if self.previous and self.version < self.previous:
            raise FetchError("Dataset moved backwards")

    @property
    def version(self) -> str:
        return self.stamp.isoformat()

    def add(self, key: str, link: str, row: dict, when: str, *, posting: bool = False):
        """Use only the publisher's date. Never substitute file, edit or fetch time."""
        title, employer, place = (_text(row.get(k)) for k in ("title", "company", "location"))
        if not all((title, employer, place, key, link)) or not isinstance(when, str):
            self.invalid += 1
            return
        try:
            if len(when) == 10:
                day = date.fromisoformat(when)
            else:
                instant = _time(when)
                if instant > self.now or instant > self.stamp + timedelta(minutes=5):
                    self.invalid += 1
                    return
                when = instant.isoformat()
                day = instant.date()
        except (ValueError, FetchError):
            self.invalid += 1
            return
        age = (self.now.date() - day).days
        if age < 0 or day > self.stamp.date():
            self.invalid += 1
        elif age <= 60:
            # Snapshot time cannot establish an individual job's first discovery.
            job = Job(key, title, link, place, employer=employer, board_posted=when,
                      posted=when if posting else "")
            (self.jobs if age < 7 else self.history).append(job)


# Trusted host and vacancy path pairs. Never use a tracking or application redirect.
_DACH_LINKS = {
    "smartrecruiters": r"jobs\.smartrecruiters\.com/[\w.-]+/\d+",
    "personio": r"[\w-]+\.jobs\.personio\.(?:de|com)/job/\d+",
    "ashby": r"jobs\.ashbyhq\.com/[\w.-]+/[a-f0-9-]{36}",
    "lever": r"jobs\.(?:eu\.)?lever\.co/[\w.-]+/[a-f0-9-]{36}",
    "adzuna": r"www\.adzuna\.(?:de|at|ch)/details/\d+(?:\?utm_[\w=&.-]+)?",
    "workable": r"apply\.workable\.com/(?:[\w-]+/)?j/[A-Za-z0-9]+/?",
    "recruitee": r"[\w-]+\.recruitee\.com/o/[\w%.-]+",
    "teamtailor": (r"(?:[\w-]+\.teamtailor\.com|career\.ascom\.com|ch-karriere\.wsp\.com|jobs\.anicura\.(?:de|at))"
                   r"/(?:de/)?jobs/\d+-[\w%.-]+"),
    "greenhouse": (r"(?:job-boards\.(?:eu\.)?greenhouse\.io/[\w.-]+/jobs/(?P<id>\d+)(?:\?gh_jid=(?P=id))?|"
                   r"(?:www\.finanzcheck\.de|flix\.careers|bitmovin\.com|helsing\.ai|traderepublic\.com|auterion\.com)"
                   r"/[\w/-]*\?(?:jobId=\d+&)?gh_jid=\d+)"),
}


def careerkit(previous: str) -> Snapshot:
    data = http.get_json(DACH, max_bytes=8_000_000)
    if not isinstance(data, dict) or not isinstance(data.get("roles"), list) or not data["roles"]:
        raise FetchError("Missing Careerkit roles")
    rows = data["roles"]
    if data.get("count") != len(rows):
        raise FetchError("Careerkit count mismatch")
    snap = Snapshot(_time(data.get("generated_at")), previous, 36)
    health = data.get("health")
    if isinstance(health, dict):
        total, failed = health.get("sources"), health.get("sources_failed")
        if isinstance(total, int) and isinstance(failed, int) and 0 < failed <= total:
            snap.coverage = f"publisher reports {failed}/{total} sources failed"
            systems = health.get("by_ats")
            workday = systems.get("workday") if isinstance(systems, dict) else None
            if isinstance(workday, dict) and workday.get("boards") and workday["boards"] == workday.get("failed"):
                snap.coverage += " including all Workday boards"
    seen = set()
    for row in rows:
        if not isinstance(row, dict):
            raise FetchError("Invalid Careerkit row")
        link = _text(row.get("raw_url"))
        pattern = _DACH_LINKS.get(_text(row.get("source")))
        if not pattern or not re.fullmatch("https://" + pattern, link):
            snap.invalid += 1
            continue
        if row["source"] == "adzuna":
            link = link.partition("?")[0]
        if link in seen:
            raise FetchError("Repeated Careerkit vacancy")
        seen.add(link)
        snap.add(link, link, row, row.get("posted"))
    if snap.invalid == len(rows):
        raise FetchError("No readable Careerkit vacancies")
    return snap


def _level_day(text: str, anchor: date) -> str:
    # Level prints English month and day only. Resolve the December/January rollover
    # against the README's own stamp, never against a later download date.
    try:
        month, day = text.split()
        n = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split().index(month) + 1
        year = anchor.year - int(n > anchor.month)
        return date(year, n, int(day)).isoformat()
    except ValueError as exc:
        raise FetchError("Invalid Level date") from exc


def level(previous: str) -> Snapshot:
    page = http.get_text(LEVEL, max_bytes=2_000_000)
    meta = re.search(r"<!--stamp-->([A-Z][a-z]{2} \d{1,2}, \d{4} \d\d:\d\d UTC)<!--stamp-->\. (\d+) roles listed", page)
    if not meta:
        raise FetchError("Missing Level timestamp or count")
    stamp = datetime.strptime(meta[1], "%b %d, %Y %H:%M UTC").replace(tzinfo=timezone.utc)
    snap = Snapshot(stamp, previous, 8)
    seen = {}
    for line in page.splitlines():
        if not line.startswith("|") or "[Apply](" not in line:
            continue
        cells = [re.sub(r"\\([\\\x60*_{}\[\]<>|~])", r"\1", v.strip())
                 for v in re.split(r"(?<!\\)\|", line)[1:-1]]
        if len(cells) != 7:
            raise FetchError("Invalid Level table row")
        company, title, location, _, _, posted, apply = cells
        match = re.fullmatch(r"\[Apply\]\((https://jobsbylevel\.com/jobs/[a-z0-9-]+-[a-f0-9]{6})(?:\?[^)]*)?\)", apply)
        if not match:
            raise FetchError("Unexpected Level job link")
        url = match[1]
        if url in seen:  # the same role may appear in two sections
            if seen[url] != cells:
                raise FetchError("Conflicting Level rows")
            continue
        seen[url] = cells
        snap.add(url, url, dict(company=company, title=title, location=location), _level_day(posted, stamp.date()))
    if not seen or len(seen) != int(meta[2]) or snap.invalid == len(seen):
        raise FetchError("Level vacancy count mismatch")
    return snap


_COLUMNS = ["global_id", "title", "company", "location", "country_iso", "url", "is_remote",
            "posted_at", "fetched_at", "application_deadline", "is_stale", "ats_type"]


def _vacancy(platform: str, key: str, url: str) -> bool:
    """Match the vacancy ID as well as the site. rexx identifies each employer by its own domain."""
    if not re.fullmatch(r"https://[a-zA-Z0-9.-]+/[^\\\s<>|()?#]+", url):
        return False
    parts = urlsplit(url)
    if platform == "bite":
        return (bool(re.fullmatch(r"[a-f0-9]{40}", key)) and "." in parts.hostname
                and parts.path.rstrip("/") == f"/jobposting/{key}")
    if platform == "rexx":
        host, _, ident = key.partition("/")
        return (host == parts.hostname and bool(re.fullmatch(r"[\w.-]+\.[a-z]{2,}", host))
                and ident.isdigit() and parts.path.endswith("-j" + ident + ".html"))
    if platform == "coveto":
        tenant, _, ident = key.partition("/")
        return (parts.hostname == tenant + ".coveto.de" and ident.isdigit()
                and parts.path.endswith("-" + ident + ".html"))
    if platform == "breezy":
        return bool(re.fullmatch(r"[\w-]+\.breezy\.hr", parts.hostname)
                    and re.fullmatch("[a-f0-9]+", key) and parts.path.startswith("/p/" + key + "-"))
    if platform == "amazon":
        return (parts.hostname == "www.amazon.jobs" and key.isdigit()
                and bool(re.fullmatch(r"/[a-z-]+/jobs/" + key + r"/[^/]+", parts.path)))
    return (platform == "onapply" and key.isdigit() and bool(re.fullmatch(r"[\w-]+\.onapply\.de", parts.hostname))
            and parts.path == f"/details/{key}.html")


def _ats_rows(platform: str, info: dict, columns: list[str] = _COLUMNS, country: str = ""):
    """All rows of a file, or only those of one country, picked out before anything is unpacked."""
    # Read a local byte buffer only. Parquet must never resolve links, external files or a remote filesystem.
    import pyarrow.compute as pc
    import pyarrow.parquet as pq

    url = f"{STAPPLY}{platform}/jobs.parquet"
    size = info.get("parquet_size_bytes")
    if info.get("parquet") != url or not isinstance(size, int) or not 0 < size <= (MAX_WORLD_FILE if country else MAX_FILE):
        raise FetchError("Unexpected ATS file address or size")
    buf = http.request(url, max_bytes=size, timeout=120 if country else 35)
    if len(buf) != size or hashlib.sha256(buf).hexdigest() != info.get("parquet_sha256"):
        raise FetchError("ATS file size or checksum mismatch")
    with pq.ParquetFile(io.BytesIO(buf)) as table:
        count = table.metadata.num_rows
        if not 0 < count <= (1_000_000 if country else 100_000) or count != info.get("rows") or not set(columns) <= set(table.schema.names):
            raise FetchError("ATS schema or count mismatch")
        for batch in table.iter_batches(columns=columns, batch_size=2048, use_threads=False):
            if country:
                batch = batch.filter(pc.equal(batch["country_iso"], country))
            yield from batch.to_pylist()


def ats(company: Company, previous: str) -> Snapshot:
    platform = company.require("platform")
    if platform not in PLATFORMS | INDIAN_PLATFORMS:
        raise FetchError("Unsupported ATS file")
    manifest = http.get_json(STAPPLY + "manifest.json", max_bytes=2_000_000)
    if (not isinstance(manifest, dict) or not isinstance(manifest.get("by_ats"), dict)
            or not isinstance(manifest.get("stale_sources"), (dict, list))
            or platform in manifest["stale_sources"]):
        raise FetchError("Missing or stale ATS dataset")
    info = manifest["by_ats"].get(platform)
    if not isinstance(info, dict):
        raise FetchError("Missing ATS platform in manifest")
    snap = Snapshot(_time(manifest.get("generated_at")), previous, 36)
    if previous == snap.version:
        return snap
    if reads_india(company):
        return _indian(company, platform, info, snap)
    seen = set()
    vacancies: dict[str, dict] = {}
    for row in _ats_rows(platform, info):
        ident = _text(row["global_id"])
        if row["ats_type"] != platform or not ident.startswith(platform + ":") or ident in seen:
            raise FetchError("Wrong platform or repeated ATS identifier")
        seen.add(ident)
        if str(row["is_stale"]).lower() not in ("true", "false"):
            raise FetchError("Missing ATS freshness flag")
        if str(row["is_stale"]).lower() == "true":
            continue
        country = row["country_iso"]
        remote = str(row["is_remote"]).lower() == "true"
        if country != "DE" and not (remote and country in _EUROPE):
            continue
        if not row["posted_at"] or not row["fetched_at"]:
            continue
        fetched = _time(str(row["fetched_at"]))
        if not -timedelta(minutes=5) <= snap.now - fetched <= timedelta(hours=48):
            continue
        deadline = row["application_deadline"]
        if deadline and str(deadline)[:10] < snap.now.date().isoformat():
            continue
        posted = str(row["posted_at"])
        # A midnight timestamp just gives a day. Do not assign UTC to a local wall clock.
        try:
            parsed = datetime.fromisoformat(posted)
        except ValueError:
            snap.invalid += 1
            continue
        if posted[11:19] == "00:00:00" or parsed.tzinfo is None:
            posted = posted[:10]
        if posted[:10] < (snap.now.date() - timedelta(days=60)).isoformat():
            continue
        link = _text(row["url"])
        if platform == "amazon":
            ident = re.sub(r"@loc\d+$", "", ident)
        if not _vacancy(platform, ident.split(":", 1)[1], link):
            snap.invalid += 1
            continue
        place = _text(row["location"])
        if country == "DE" and "germany" not in place.lower():
            place = (place + ", Germany").strip(", ")
        if remote and "remote" not in place.lower():
            place = (place or country) + " (Remote)"
        row["location"] = place
        if ident in vacancies:
            first = vacancies[ident]
            first["location"] = "; ".join(dict.fromkeys([first["location"], row["location"]]))
            first["posted_at"] = min(first["posted_at"], posted)
        else:
            vacancies[ident] = dict(row, url=link, posted_at=posted)
    if len(seen) != info.get("rows"):
        raise FetchError("ATS row count mismatch")
    for ident, row in vacancies.items():
        # Match the direct BITE reader's globally unique ID even when employer aliases differ.
        key = ident.removeprefix("bite:") if platform == "bite" else ident
        snap.add(key, row["url"], row, row["posted_at"], posting=True)
    if snap.invalid and not (snap.jobs or snap.history):
        raise FetchError("No readable ATS vacancies")
    return snap


_INDIAN_LINKS = {   # what a job's address must look like; {host} and {id} come from its identifier in the file
    "amazon": r"https://www\.amazon\.jobs/en/jobs/{id}/[\w%-]*",
    "apple": r"https://jobs\.apple\.com/en-us/details/{id}(?:/[\w%-]*)?",
    "brassring": r"https://[\w.-]+/TGnewUI/Search/home/HomeWithPreLoad\?[^#\s]*\bjobid={id}",
    "comeet": r"https://[\w.-]+/\S*{id}\S*",
    "dayforce": r"https://jobs\.dayforcehcm\.com/(?:[\w-]+/)+jobs/{id}",
    "gem": r"https://jobs\.gem\.com/[\w.-]+/{id}",
    "jobvite": r"https://{host}/job/{id}(?:\?nl=1)?",
    "meta": r"https://www\.metacareers\.com/jobs/{id}/",
    "paradox": r"https://{host}/(?:[^?#\s]+/)?job/{id}",
    "pinpoint": r"https://[\w.-]+/(?:[\w-]+/)?postings/[0-9a-f-]{36}",
    "recruiterbox": r"https://[\w-]+\.hire\.trakstar\.com/jobs/{id}/",
    "recruiterflow": r"https://{host}/jobs/{id}",
    "taleo": r"https://\w+\.tbe\.taleo\.net/\w+/ats/careers/v2/viewRequisition\?org=\w+&cws=\d+&rid={id}",
    "tesla": r"https://www\.tesla\.com/careers/search/job/(?:[\w%-]*-)?{id}",
    "ukg": r"https://recruiting\d*\.ultipro\.(?:com|ca)/\w+/JobBoard/[\w-]+/OpportunityDetail\?opportunityId={id}",
    "ycombinator": r"https://www\.ycombinator\.com/companies/[\w-]+/jobs/[\w-]+",
    "zoho_recruit": r"https://[\w.-]+/jobs/[\w-]+/{id}",
    "avature": r"https://{host}/(?:[^?#\s]+/)?(?:{id}(?:\?[^#\s]*)?|JobDetail\?jobId={id})",
    "bamboohr": r"https://{host}/careers/{id}",
    "career_site": r"https://{host}{id}",
    "cornerstone": r"https://{host}/ux/ats/careersite/\d+/home/requisition/{id}\?c=[\w-]+",
    "darwinbox": r"https://[\w-]+\.darwinbox\.(?:in|com)/ms/candidate(?:v\d)?/(?:[\w-]+/)*{id}",
    "jazzhr": r"https://[\w-]+\.applytojob\.com/apply/jobs/details/{id}",
    "keka": r"https://{host}/careers/(?:[\w-]+/)?jobdetails/{id}",
    "rippling": r"https://ats\.rippling\.com/(?:[\w.-]+/)+jobs/{id}",
    "talentbrew": r"https://{host}/(?:[^?#\s]+/)?{id}",
    "taleo_enterprise": r"https://{host}\.taleo\.net/careersection/[\w-]+/jobdetail\.ftl\?job={id}(?:&lang=[\w-]+)?",
    "workable": r"https://apply\.workable\.com/j/{id}",
}


# Their text in the file (nearly) never says how many years they ask for, so only titles for beginners count: IBM (3,265 ads),
# Amazon (2,285; its demands stand in a part that the file leaves out), UBS and Deltek.
_SILENT = {"IBM", "Amazon", "UBS", "Deltek"}
_FIRST_GRADE = re.compile(r"\b(?:I|1)\b|\b(?i:associate|trainee|graduate|fresher|early career|entry level)\b(?! director| manager| vice)")


def _beginner(employer: str, title: str) -> bool:
    """Amazon calls the first grade "Data Engineer I" or "IT Support Associate". At IBM these words say less."""
    return is_junior(title) or employer != "IBM" and bool(_FIRST_GRADE.search(title))


def _years(row: dict) -> int | None:
    """The years an ad asks for: its field `experience` or its text, whichever wants more. A bare 0 in the field is
    often just not filled in, so it counts only when the text says nothing else, and then as "not stated"."""
    said = years_asked(str(row["description"] or ""))
    try:
        named = int(float(row["experience"]))
    except (TypeError, ValueError):
        named = 0
    return max(named, said or 0) if named else said


def _indian(company: Company, platform: str, info: dict, snap: Snapshot) -> Snapshot:
    """Every open job in India of the last INDIAN_DAYS days, with the years and degrees its own text asks for: no page
    is opened later, so jobs that ask for more than [experience] max_years stay out here already."""
    seen, columns = set(), [*_COLUMNS, "experience", "employment_type", "description"]
    for row in _ats_rows(platform, info, columns, "IN"):
        ident = _text(row["global_id"])
        if platform == "zoho_recruit" and ident in seen:          # one employer under two addresses
            continue
        if row["ats_type"] != platform or not ident.startswith(platform + ":") or ident in seen:
            raise FetchError("Wrong platform or repeated ATS identifier")
        seen.add(ident)
        if row["country_iso"] != "IN" or str(row["is_stale"]).lower() != "false" or row["employment_type"] in ("INTERN", "PART_TIME"):
            continue
        dated = bool(row["posted_at"])
        if not (dated or platform in UNDATED) or not row["fetched_at"] or snap.now - _time(str(row["fetched_at"])) > timedelta(hours=48):
            continue
        host, _, number = ident.removeprefix(platform + ":").rpartition(":")
        if platform in ("brassring", "comeet"):
            number = number.rpartition("/")[2]                     # employer/job
        elif platform == "amazon":
            number = number.partition("@")[0]                      # 123@loc1: one job in several towns
        # Comeet's jobs stand on the employers' own sites, which write 8A.25C also as 8a-25c or 8A25C.
        wanted = "(?i:" + "[.-]?".join(map(re.escape, number.split("."))) + ")" if platform == "comeet" else re.escape(number)
        form = _INDIAN_LINKS[platform].replace("{id}", wanted).replace("{host}", re.escape(host.split(":")[0]))
        link, title, employer = _text(row["url"]), _text(row["title"]), _text(row["company"])
        try:
            said = str(row["posted_at"]) if dated else snap.now.isoformat()
            stamp = _time(said + "+00:00" if re.fullmatch(r"[\d-]{10}[T ][\d:.]+", said) else said)   # a bare day, or no time zone
        except FetchError:
            snap.invalid += 1
            continue
        if not title or not employer or not re.fullmatch(form, link) or stamp > snap.now:
            snap.invalid += 1
            continue
        if snap.now - stamp > timedelta(days=INDIAN_DAYS):
            continue
        years = _years(row)
        if years is None and employer in _SILENT:
            if not _beginner(employer, title):
                continue
        elif years is not None and years > company.filters.max_years and not is_junior(title):
            continue
        place = _text(row["location"]) or "India"
        if str(row["is_remote"]).lower() == "true" and "remote" not in place.lower():
            place += " (Remote)"
        # Midnight stands for a day and says nothing about the hour. Darwinbox writes midnight in India, 18:30 UTC of the day before.
        clock = (stamp.hour, stamp.minute, stamp.second)
        when = (stamp + timedelta(hours=5, minutes=30)).date().isoformat() if clock[:2] == (18, 30) else stamp.date().isoformat() if clock == (0, 0, 0) else stamp.isoformat()
        when = when if dated else ""
        text = _text(row["description"])
        # Zoho's own numbers, as in indian_sites.zoho: an employer that is also read directly alerts once (Store.seen_elsewhere).
        snap.jobs.append(Job(number if platform == "zoho_recruit" else ident, title, link, place, posted=when, board_posted=when, employer=employer, category=text[:1500],
                             years=years, degrees=" ".join(degrees_named(text))))
    if not snap.jobs:
        raise FetchError("No readable ATS vacancies")
    return snap


_EUROPE = set("AT BE BG HR CY CZ DK EE FI FR GR HU IS IE IT LV LI LT LU MT NL NO PL PT RO SK SI ES SE CH".split())
