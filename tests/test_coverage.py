"""Coverage, scheduling and timestamp regressions. Offline only."""
import json
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path

import pytest

from jobwatcher import alert_text, config, http, open_page, sources, watcher
from jobwatcher.models import Job
from jobwatcher.store import Store


@pytest.fixture(scope="module")
def cfg():
    return config.load(Path(__file__).resolve().parents[1] / "config.toml")


@pytest.fixture(scope="module")
def boards(cfg):
    return {c.name: c for c in cfg.companies}


def test_priority_and_long_wait_without_raising_site_budget(cfg, boards, monkeypatch):
    assert cfg.priority_companies <= boards.keys()
    monkeypatch.setattr(watcher, "company_lane", lambda c: ("site", 2))
    companies = [config.Company(f"x{i}", "greenhouse", {}, cfg.filters) for i in range(10)]
    last = {c.name: i for i, c in enumerate(companies)}
    active = {c.name: "active" for c in companies[1:-1]}
    now, later = watcher.within_budget(companies, active, last, budget=12, priority=frozenset({"x9"}))
    assert {c.name for c in now} == {"x0", "x1", "x2", "x3", "x4", "x9"}
    assert len(later) == 4


def test_preserve_baseline_and_recover_utc_dates():
    now = datetime(2026, 12, 27, 12, 10, tzinfo=timezone.utc)
    j = Job("10", "Intern", "https://example.org", first_seen="2026-12-10T12:00:00Z")
    rows = [("", "Test", j)]
    data = json.loads(open_page.data(rows, config.Filters(), now=now))["jobs"][0]
    assert data["day"] == data["seen"] == ""
    assert data["freshness"] == "already listed by 2026-12-10 (posting date unknown)"
    assert data["observed_by"] == j.first_seen
    j = replace(j, posted="2026-12-27 12:00:00 UTC")
    assert alert_text.freshness(j, now) == "posted under 1 hour ago"
    assert watcher._date(j.posted).hour == 12


def test_escaped_utf8_redirect_has_to_preserve_the_same_job(monkeypatch):
    u = "https://jobs.example/job/M%C3%BCnchen-Praktikum-%28IT%29/123456/"
    hops = []

    def hop(url, *args):
        hops.append(url)
        if url == u:
            return "/job/München-Praktikum-(IT)/789123-de_DE/".encode().decode("latin-1")
        return b"ok", url

    monkeypatch.setattr(http, "_one_hop", hop)
    assert http.request(u) == b"ok"
    assert hops[-1] == "https://jobs.example/job/M%C3%BCnchen-Praktikum-(IT)/789123-de_DE/"
    assert not sources.leads_elsewhere(u, hops[-1])
    assert sources.leads_elsewhere(u, hops[-1].replace("IT", "Finance"))
    assert sources.leads_elsewhere(u, hops[-1].replace("jobs.example", "other.example"))


def test_sitemaps_and_servicenow_location(boards, monkeypatch):
    board = boards["ServiceNow"]
    url = "https://careers.servicenow.com/jobs/jbr12345/software-intern/"
    page = f"<urlset><url><loc>{url}</loc></url></urlset>"
    monkeypatch.setattr(sources, "get_text", lambda *a, **kw: page)
    j, = sources.fetch_jobs(board)
    assert j.id == "jbr12345" and j.title == "software intern"
    page = """<h1 class="hero-heading">Software Intern</h1>
    <span class="job-location-item"><a>Berlin</a></span>
    <svg><use href="icon#calendar-clock"></use></svg> <time datetime="2026-12-20"></time>"""
    assert sources.page_posting(url) == dict(title="Software Intern", location="Berlin", posted="2026-12-20")
    page = "<sitemapindex><sitemap><loc>https://unrelated.invalid/sitemap1.xml</loc></sitemap></sitemapindex>"
    with pytest.raises(http.FetchError, match="index"):
        sources.fetch_jobs(boards["HPE"])


def test_schindler_mobile_copy_does_not_swallow_location(boards):
    a = '<a href="/abc/job/Berlin-role/1234/">Werkstudent IT</a>'
    page = f'<tr class="data-row">{a}{a}<span class="jobLocation">Berlin, DE</span><span class="jobDate">Dec 26, 2026</span></tr>'
    j, = sources._schindler("https://job.schindler.com", page, boards["Schindler"].require("link_pattern"))
    assert j.location == "Berlin, Germany" and j.posted == "2026-12-26"


def test_worldwide_sitemap_waits_for_place_before_alerting(cfg, boards, tmp_path, monkeypatch):
    board = replace(boards["ServiceNow"], filters=config.Filters(include=["intern"], locations=["Berlin"]))
    cfg = replace(cfg, companies=[board], market_log=None)
    store = Store(tmp_path / "test.db")
    jobs = [Job("1", "Software Intern", "https://example.org/1")]
    monkeypatch.setattr(watcher, "fetch_jobs", lambda c: jobs)
    monkeypatch.setattr(watcher, "page_posting", lambda u: {})
    assert watcher.check_once(cfg, store, []).baselined == {"ServiceNow": 1}
    assert not store.open_jobs()
    jobs.append(Job("2", "Data Intern", "https://example.org/2"))
    waiting = watcher.check_once(cfg, store, [], force_all=True)
    assert not waiting.alerted and not waiting.lost
    monkeypatch.setattr(watcher, "page_posting", lambda u: {"location": "Berlin" if u.endswith("2") else "Tokyo"})
    resolved = watcher.check_once(cfg, store, [], force_all=True)
    assert [j.id for j in resolved.alerted["ServiceNow"]] == ["2"]
    assert not watcher.check_once(cfg, store, [], force_all=True).alerted
    store.close()


def test_dates_from_repaired_reader_fill_blanks_without_moving_known_day(tmp_path):
    store = Store(tmp_path / "dates.db")
    job = Job("10", "Engineer", "https://example.org")
    assert store.record("Company", [job])
    for day in ("2026-10-01", "2026-12-27"):
        assert not store.record("Company", [replace(job, posted=day)])
    assert store.recent()[0][2].posted == "2026-10-01"
    store.close()
