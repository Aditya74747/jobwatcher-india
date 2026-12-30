"""BWI, Aldi Nord, ETH Zurich and Google's job file (2026-12-25), read with the entries of the real config.toml."""

import json
from pathlib import Path

import pytest

from jobwatcher import alert_text, sources
from jobwatcher.config import Company, Filters, load
from jobwatcher.http import FetchError
from jobwatcher.models import Job


@pytest.fixture(scope="module")
def watched() -> dict[str, Company]:
    with pytest.MonkeyPatch.context() as m:
        m.setenv("JOBWATCHER_NTFY_TOPIC", "test")
        cfg = load(Path(__file__).parent.parent / "config.toml")
    return {c.name: c for c in cfg.companies}


def bwi_page(*links: str) -> str:
    rows = [{"@type": "ListItem", "position": i, "url": "https://www.bwi.de" + u} for i, u in enumerate(links, 1)]
    data = {"@context": "https://schema.org", "@type": "ItemList", "itemListElement": rows}
    return ('<script type="application/ld+json">{"@type": "Organization", "url": "https://www.bwi.de"}</script>'
            f'<script type="application/ld+json">{json.dumps(data)}</script>'
            '<a href="/karriere/stellenangebote/job/only-shown-m-w-d-11111">Only shown</a>')


GOOGLE = """<?xml version="1.0"?><jobs><updated>2026-12-25</updated>
<job><published>2026-10-07T11:09:48Z</published><jobid>86733</jobid><title>Student Researcher, 2027</title>
<url>https://careers.google.com/jobs/results/86733-student/</url><isRemote>No</isRemote>
<categories><category>SOFTWARE_ENGINEERING</category></categories><locations>
<location><city>Zürich</city><state/><country>Switzerland</country></location>
<location><city>Munich</city><state/><country>Germany</country></location></locations></job>
<job><jobid>9</jobid><title>Account Manager &amp;amp; Sales</title><isRemote>Yes</isRemote><categories/>
<locations><location><city>Austin</city><state>TX</state><country>USA</country></location></locations></job></jobs>"""


def test_a_file_without_jobs_is_an_error(watched, monkeypatch):
    monkeypatch.setattr(sources, "request", lambda url, **kw: b"<jobs><updated>2026-12-25</updated></jobs>")
    with pytest.raises(FetchError):
        sources.fetch_jobs(watched["Google"])


@pytest.mark.parametrize("title, place, line", [
    ("Werkstudent KI, Homeoffice möglich", "Berlin", "home office possible, ask how many days"),
    ("Werkstudent KI", "Remote - Germany", "remote/hybrid"),
    ("Werkstudent KI (100% Homeoffice)", "Berlin", "remote/hybrid"),
    ("Werkstudent KI (kein Homeoffice)", "Berlin", ""),
    ("Werkstudent KI", "Berlin", ""),
])
def test_the_alert_says_what_is_known_about_home_office(title, place, line):
    _, text = alert_text.describe("Muster AG", Job("1", title, "u", place))
    assert (f"🏠 {line}" in text) if line else ("🏠" not in text)


def servicenow_card(number: int, title: str, *places: str) -> str:
    where = "".join(f'<span class="job-location-item">{p}</span> ' for p in places)
    return (f'<div class="card"><h2><a href="/jobs/jbr{number}/x/">{title}</a></h2><button>Save {title}</button>'
            f'<ul><li><span class="job-locations">{where}</span></li></ul></div>')


def test_html_takes_the_places_beside_each_link(monkeypatch):
    pages = {"1": '<span class="job-location-item">Filter: Paris</span><a href="/teams/">Teams</a>'
                  + servicenow_card(1, "Intern AI", "Munich", "Berlin", "Munich") + servicenow_card(2, "Data Engineer"),
             "2": servicenow_card(3, "Consultant", "D&#xFC;sseldorf")}
    asked = []

    def fake(url, **kw):
        asked.append(url.split("&page=")[1].split("&")[0])
        return pages.get(asked[-1], "<html>No jobs</html>")
    monkeypatch.setattr(sources, "get_text", fake)
    board = Company("Sample", "html", {"url": "https://example.org/jobs/?k=x&page={search}",
                    "search": ["1", "2", "3", "4"], "place_class": "job-location-item",
                    "link_pattern": r"/jobs/jbr\d+/"}, Filters())
    assert [(j.title, j.location) for j in sources.fetch_jobs(board)] == [
        ("Intern AI", "Munich; Berlin"), ("Data Engineer", ""), ("Consultant", "Düsseldorf")]   # not the next card's place
    assert asked == ["1", "2", "3", "4"]


