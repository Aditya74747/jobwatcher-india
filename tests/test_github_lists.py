"""Job lists in public GitHub repositories: read from their file alone, their links are never opened."""

import json
import sqlite3
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest

from jobwatcher import config, github_lists, sources, watcher
from jobwatcher.http import FetchError

TODAY = datetime.now(timezone.utc).date()
DAY = TODAY.isoformat()


@pytest.fixture(scope="module")
def filters():
    return config.load(Path(__file__).parent.parent / "config.toml").filters


def read(monkeypatch, filters, path, data, **options):
    asked = []

    def request(url, **_):
        asked.append(url)
        return data if isinstance(data, bytes) else data.encode()
    monkeypatch.setattr(github_lists, "request", request)
    c = config.Company("List", "github_list", {"repo": "someone/jobs", "path": path, **options}, filters)
    jobs = sources.fetch_jobs(c)
    assert asked == [f"https://raw.githubusercontent.com/someone/jobs/HEAD/{path}"]     # nothing else is contacted
    return jobs


def naukri(words, low, day=TODAY, number=1):
    return f"https://www.naukri.com/job-listings-{words}-{low}-to-{low + 2}-years-{day:%d%m%y}{number:06}"


def database(tmp_path, rows):
    file = tmp_path / "x.db"
    db = sqlite3.connect(file)
    db.execute("CREATE TABLE seen_jobs (title TEXT, company TEXT, job_url TEXT, first_seen_ist TEXT)")
    db.executemany("INSERT INTO seen_jobs VALUES (?, ?, ?, ?)", rows)
    db.commit()
    db.close()
    return file.read_bytes()


def test_naukri_links_say_town_years_and_day(monkeypatch, filters, tmp_path):
    old = TODAY - timedelta(days=45)
    data = database(tmp_path, [
        ("HR Executive", "Acme", naukri("hr-executive-acme-pune-hyderabad", 0), DAY), ("Java Developer", "Acme", naukri("java-developer-acme-pune", 5), DAY),
        ("Accountant", "Acme", naukri("accountant-acme-chennai", 1, old), DAY), ("Recruiter", "Acme", "https://in.linkedin.com/jobs/view/1", DAY)])
    [job] = read(monkeypatch, filters, "x.db", data, table="seen_jobs", only=r"naukri\.com")
    assert (job.title, job.location, job.years, job.posted) == ("HR Executive", "Pune, Hyderabad, India", 0, DAY)
    with pytest.raises(FetchError):
        read(monkeypatch, filters, "x.db", data, table="other")
    with pytest.raises(FetchError):
        read(monkeypatch, filters, "x.db", b"not a database", table="seen_jobs")


def test_a_json_list(monkeypatch, filters):
    row = {"title": "Data Analyst", "company": {"name": "Acme"}, "locations": ["Bengaluru"], "apply_url": "https://acme.test/1?utm_source=x&id=7", "posted_at": DAY}
    rows = [row, row | {"apply_url": "https://acme.test/2", "experience": {"min": 4.0}}, row | {"apply_url": "https://acme.test/3", "type": "Internship"},
            row | {"apply_url": "https://acme.test/4", "status": "EXPIRED"}, row | {"apply_url": "https://acme.test/7", "closed": "2026-12-30"}, row | {"apply_url": "https://acme.test/5", "source": "Telegram @x"},
            row | {"apply_url": "javascript:alert(1)"}, row | {"apply_url": "https://acme.test/6", "locations": []}]
    [job] = read(monkeypatch, filters, "a/jobs.json", json.dumps({"jobs": rows}), skip="telegram")
    assert (job.id, job.employer, job.location, job.years) == ("https://acme.test/1?id=7", "Acme", "Bengaluru, India", None)
    with pytest.raises(FetchError):
        read(monkeypatch, filters, "jobs.json", '{"other": []}')


def test_readme_tables_with_a_section(monkeypatch, filters):
    text = """## Internships
| Company | Role | Location | Apply | Posted |
| --- | --- | --- | --- | --- |
| Acme | Tester | Pune | [Apply](https://acme.test/0) | today |

## Fresher jobs (0-1 years)
| Company | Role | Location | Apply | Posted |
| --- | --- | --- | --- | --- |
| **[Acme](https://list.test/acme)** 🌍 | 🆕 QA \\| Test Engineer | Pune | [Apply](https://acme.test/1) · [Details](https://list.test/1) | 2d |
"""
    [job] = read(monkeypatch, filters, "README.md", text, section="Fresher jobs", most_years=1)
    assert (job.title, job.employer, job.url, job.years) == ("QA | Test Engineer", "Acme", "https://acme.test/1", 1)
    assert job.posted == (TODAY - timedelta(days=2)).isoformat()


def test_a_csv_list_drops_what_it_no_longer_sees(monkeypatch, filters):
    gone = (TODAY - timedelta(days=6)).isoformat()
    text = f"title,company,location,url,first_seen,last_seen\nClerk,TCS,Pune,https://t.test/1,{DAY},{DAY}\nClerk,TCS,Pune,https://t.test/2,{gone},{gone}\n"
    assert [j.url for j in read(monkeypatch, filters, "jobs.csv", text)] == ["https://t.test/1"]


def test_a_list_nobody_keeps_up_is_an_error(monkeypatch, filters):
    old = (TODAY - timedelta(days=9)).isoformat()
    with pytest.raises(FetchError, match="no longer kept up"):
        read(monkeypatch, filters, "jobs.csv", f"title,company,location,url,posted\nClerk,TCS,Pune,https://t.test/1,{old}\n")


@pytest.mark.parametrize("text,day", [
    ("2026-12-30T07:05:18Z", date(2026, 12, 30)), ("30 Dec 2026", date(2026, 12, 30)), ("Dec 30", date(2026, 12, 30)), ("30 Sept", date(2026, 9, 30)), ("today", date(2027, 1, 2)),
    ("3d", date(2026, 12, 30)), ("2 days ago", date(2026, 12, 31)), (0, date(2027, 1, 2)), (5, date(2026, 12, 28)), ("5 h ago", date(2027, 1, 2)), ("31 Feb 2026", None), ("soon", None),
])
def test_days(text, day):
    assert github_lists.day_of(text, date(2027, 1, 2)) == day


def test_only_fresh_listings_may_alert_and_links_stay_unopened(filters):
    c = config.Company("List", "github_list", {}, filters)
    job = lambda days: sources.Job("1", "Clerk", "https://t.test/1", board_posted=(TODAY - timedelta(days=days)).isoformat() if days is not None else "")   # noqa: E731
    assert [watcher.is_old_posting(c, job(d)) for d in (0, 2, 3, None)] == [False, False, True, True]
    assert "github_list" in config.MANUAL_LINK_TYPES and "github_list" in config.MANY_EMPLOYERS
