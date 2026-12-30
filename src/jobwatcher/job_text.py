"""The whole text of one job, to read the years of experience and the degrees it asks for (fields.py).

The big hiring systems give it over the same public interface their job lists come from; other sites on the
job's own page. One request per job, and only for jobs that pass every other filter."""

from __future__ import annotations

import html as html_lib
import re
from urllib.parse import parse_qs, quote, urljoin, urlparse

from .config import Company
from .models import Job
from .indian_sites import listed_text, zoho_text
from .sources import _PRIVACY, _job_page, get_json, get_text

MOST = 20_000
_BLOCKS = re.compile(r"<(script|style|nav|header|footer|form|select|noscript|svg)\b.*?</\1>", re.S | re.I)
_BREAKS = re.compile(r"</?(?:li|p|br|div|h\d|ul|ol|tr)\b[^>]*>", re.I)


def plain(html: str) -> str:
    """HTML as text; the end of a line or list item stays a full stop, so two demands don't run into each other."""
    text = html_lib.unescape(html_lib.unescape(html))
    text = re.sub(r"<[^>]+>", " ", _BREAKS.sub(" . ", _BLOCKS.sub(" ", text)))
    return re.sub(r"(?:\s*\.\s*){2,}", ". ", re.sub(r"\s+", " ", text)).strip()[:MOST]


def _greenhouse(c: Company, job: Job) -> str:
    url = urlparse(job.url)
    number = (parse_qs(url.query).get("gh_jid") or [job.id])[0]
    data = get_json(f"https://boards-api.greenhouse.io/v1/boards/{quote(c.require('board'))}/jobs/{quote(number)}")
    return str(data.get("content") or "")


def _smartrecruiters(c: Company, job: Job) -> str:
    data = get_json(f"https://api.smartrecruiters.com/v1/companies/{quote(c.require('company'))}/postings/{quote(job.id)}")
    sections = (data.get("jobAd") or {}).get("sections") or {}
    experience = (data.get("experienceLevel") or {}).get("label") or ""
    return " <p> ".join([str((sections.get(k) or {}).get("text") or "") for k in ("jobDescription", "qualifications", "additionalInformation")]
                        + ["entry level" if experience == "Entry Level" else ""])


def _lever(c: Company, job: Job) -> str:
    host = "api.eu.lever.co" if c.options.get("region") == "eu" else "api.lever.co"
    data = get_json(f"https://{host}/v0/postings/{quote(c.require('site'))}/{quote(job.id)}?mode=json")
    lists = " ".join(f"<p>{x.get('text') or ''}</p>{x.get('content') or ''}" for x in data.get("lists") or [])
    return f"{data.get('description') or ''} {lists} {data.get('additional') or ''}"


def _oracle(c: Company, job: Job) -> str:
    board = c.require("url").rstrip("/").removesuffix("/jobs")
    site = c.options.get("site_number") or board.rsplit("/", 1)[-1]
    data = get_json(urljoin(board, "/hcmRestApi/resources/latest/recruitingCEJobRequisitionDetails")
                    + f"?expand=all&onlyData=true&finder=ById;Id=%22{quote(job.id)}%22,siteNumber={quote(str(site), safe='')}")
    row = (data.get("items") or [{}])[0]
    return " <p> ".join(str(row.get(k) or "") for k in ("ExternalDescriptionStr", "ExternalResponsibilitiesStr", "ExternalQualificationsStr", "StudyLevel"))


_READERS = {"greenhouse": _greenhouse, "smartrecruiters": _smartrecruiters, "lever": _lever, "oracle": _oracle}


def job_text(c: Company, job: Job) -> str:
    """The job's text, "" if its page gives none. Raises what http.py raises when the site can't be read."""
    if c.type in _READERS:
        return _PRIVACY.sub(" ", plain(_READERS[c.type](c, job)))
    if said := listed_text(c, job) if c.type in ("infosys", "zoho", "law_jobs") else "":
        return plain(said)
    if c.type == "zoho":
        return plain(zoho_text(get_text(job.url)))
    if len(job.category) > 1500:          # the list gave the whole text already
        return plain(job.category)
    page, item = _job_page(job.url)
    text = plain(" <p> ".join(str(item.get(k) or "") for k in ("description", "qualifications", "experienceRequirements", "educationRequirements", "responsibilities", "skills")))
    return _PRIVACY.sub(" ", text if len(text) > 400 else plain(page))
