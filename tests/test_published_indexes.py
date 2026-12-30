"""Exercise the production filter path with synthetic snapshots only."""
import hashlib
import io
from datetime import datetime, timedelta, timezone

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from jobwatcher import config, http, indexes, sources, watcher
from jobwatcher.models import Job
from jobwatcher.store import Store


def role(number, when, title="Software Intern", city="Berlin"):
    return dict(raw_url=f"https://jobs.smartrecruiters.com/Example/{number}", title=title,
                source="smartrecruiters", company="Example", location=city + ", Germany", posted=when)


def test_careerkit_validation(monkeypatch):
    c = config.Company("test", "careerkit", {}, config.Filters())
    now = datetime.now(timezone.utc)
    rows = [role(1, now.isoformat()), role(2, (now - timedelta(days=14)).isoformat()),
            dict(role(3, now.isoformat()), raw_url="https://jobs.smartrecruiters.com.bad.example/company/3"),
            role(4, (now + timedelta(days=1)).isoformat())]
    data = dict(generated_at=now.isoformat(), count=4, roles=rows)
    monkeypatch.setattr(http, "get_json", lambda *a, **kw: data)
    jobs = sources.fetch_jobs(c)
    assert len(jobs) == 1 and len(jobs.history) == 1 and jobs.gaps
    assert jobs[0].board_posted == now.isoformat() and not jobs[0].posted and not jobs[0].indexed
    with pytest.raises(http.FetchError, match="backwards"):
        sources.fetch_jobs(c, previous_snapshot=(now + timedelta(minutes=10)).isoformat())
    for change in (dict(count=3), dict(count=4, generated_at=(now - timedelta(days=2)).isoformat()),
                   dict(generated_at=(now + timedelta(days=2)).isoformat())):
        data.update(change)
        with pytest.raises(http.FetchError):
            sources.fetch_jobs(c)


def test_level_dates_and_repeated_sections(monkeypatch):
    c = config.Company("test", "level_index", {}, config.Filters())
    now = datetime.now(timezone.utc)
    head = f"Last updated: <!--stamp-->{now:%b %d, %Y %H:%M UTC}<!--stamp-->. 1 roles listed."
    row = (rf"| Example | Data Intern \| ML \[Data\_Ops\] | Berlin, Germany | AI | | {now:%b %d} | "
           "[Apply](https://jobsbylevel.com/jobs/example-123abc?utm_source=github) |")
    text = "\n".join([head, row, row])
    monkeypatch.setattr(http, "get_text", lambda *a, **kw: text)
    job, = sources.fetch_jobs(c)
    assert job.title == "Data Intern | ML [Data_Ops]" and job.board_posted == now.date().isoformat()
    assert job.url == "https://jobsbylevel.com/jobs/example-123abc" and not job.posted
    assert indexes._level_day("Dec 31", now.date().replace(year=2027, month=1, day=1)) == "2026-12-31"
    for bad in [head, head + "\n" + row.replace(".com/", ".com.example/"), head.replace("1 roles", "2 roles") + "\n" + row]:
        text = bad
        with pytest.raises(http.FetchError):
            sources.fetch_jobs(c)


def parquet(rows):
    out = io.BytesIO()
    pq.write_table(pa.Table.from_pylist(rows), out)
    return out.getvalue()


def test_bite_parquet_matches_direct_id_and_rejects_mismatches(monkeypatch, tmp_path):
    now = datetime.now(timezone.utc)
    key = "a" * 40
    row = dict(global_id="bite:" + key, company="Example", title="Werkstudent IT", location="Berlin",
               is_stale=False, country_iso="DE", is_remote=False, ats_type="bite", fetched_at=now.isoformat(),
               application_deadline=None, posted_at=now.date().isoformat(), url="https://jobs.example.org/jobposting/" + key)
    rows = [row, dict(row, global_id="bite:" + "b" * 40), dict(row, global_id="bite:abc", url="https://example.org/jobposting/abc")]
    monkeypatch.setattr(http, "get_json", lambda *a, **k: dict(
        generated_at=now.isoformat(), by_ats={"bite": {"rows": 3}}, stale_sources={}))
    monkeypatch.setattr(indexes, "_ats_rows", lambda *a: iter(rows))
    c = config.Company("BITE export", "ats_index", {"platform": "bite"}, config.Filters())
    jobs = sources.fetch_jobs(c)
    assert jobs.gaps and [j.id for j in jobs] == [key]
    store = Store(tmp_path / "bite.db")
    store.record("Direct", [Job(key, row["title"], row["url"])])
    assert store.seen_elsewhere(c.name, jobs[0]) == "Direct"
    store.close()


def test_ats_verified_file_countries_age_and_cached_manifest(monkeypatch):
    c = config.Company("example", "ats_index", {"platform": "amazon"}, config.Filters())
    now = datetime.now(timezone.utc)
    day = now.date().isoformat()
    row = dict(global_id="amazon:123", title="Software Intern", company="Amazon", country_iso="DE",
               location="Berlin", is_remote=False, posted_at=day + "T00:00:00", application_deadline=None,
               fetched_at=now.isoformat(), is_stale=False, ats_type="amazon", url="https://www.amazon.jobs/en/jobs/123/intern")
    rows = [row, dict(row, global_id="amazon:123@loc1", location="Munich"),
            dict(row, global_id="amazon:124", country_iso="US"), dict(row, global_id="amazon:125", posted_at=None),
            dict(row, global_id="amazon:126", is_stale=True), dict(row, global_id="amazon:127", application_deadline="2000-01-01"),
            dict(row, global_id="amazon:128", url="https://www.amazon.jobs.example.com/en/jobs/128/intern"),
            dict(row, global_id="amazon:129", fetched_at=(now - timedelta(days=7)).isoformat())]
    blob = parquet(rows)
    url = indexes.STAPPLY + "amazon/jobs.parquet"
    info = dict(rows=len(rows), parquet=url, parquet_size_bytes=len(blob), parquet_sha256=hashlib.sha256(blob).hexdigest())
    meta = dict(generated_at=now.isoformat(), by_ats=dict(amazon=info), stale_sources={})
    calls = []

    def download(address, **kwargs):
        assert address == url
        calls.append(address)
        return blob

    monkeypatch.setattr(http, "get_json", lambda *a, **k: meta)
    monkeypatch.setattr(http, "request", download)
    jobs = sources.fetch_jobs(c)
    job, = jobs
    assert job.id == "amazon:123" and job.posted == day and jobs.gaps
    assert job.location == "Berlin, Germany; Munich, Germany"
    assert sources.fetch_jobs(c, previous_snapshot=jobs.snapshot).unchanged and calls == [url]
    meta["stale_sources"] = {"amazon": day}
    with pytest.raises(http.FetchError):
        sources.fetch_jobs(c)
    meta["stale_sources"] = {}
    for key, bad in [("parquet", "https://example.org/a"), ("parquet_size_bytes", 100_000_000),
                     ("rows", 123), ("parquet_sha256", "incorrect")]:
        meta["by_ats"]["amazon"] = {**info, key: bad}
        with pytest.raises(http.FetchError):
            sources.fetch_jobs(c)
    assert calls == [url] * 3


@pytest.mark.parametrize("kind", ["careerkit", "level_index", "ats_index"])
def test_alert_age_and_manual_links(kind):
    c = config.Company(kind, kind, {}, config.Filters())
    assert kind in config.MANUAL_LINK_TYPES and kind in config.MANY_EMPLOYERS
    now = datetime(2026, 12, 27, 21, tzinfo=timezone.utc)
    for when, old in [("2026-12-26", False), ("2026-12-26T20:59:00Z", True),
                      ("2026-12-27T20:58:00Z", False), ("2026-12-25", True), ("", True)]:
        assert watcher.is_old_posting(c, Job("1", "AI Intern", "", board_posted=when), now) == old


def test_baseline_copy_on_another_index_and_distinct_cities(tmp_path):
    store = Store(tmp_path / "test.db")
    today = datetime.now(timezone.utc).date().isoformat()
    original = Job("123", "Software Intern", "", "Berlin, Germany", employer="Company", board_posted=today)
    store.record("First", [original])
    store.note_open("First", "student", {"123"}, [original])
    store.save_snapshot("First", today)
    jobs = [Job("456", original.title, "", city, employer="Company", board_posted=today)
            for city in ("Berlin", "Hamburg")]
    store.mark_index_copies("Second", jobs, [])
    assert jobs[0].earlier_listing == today and not jobs[1].earlier_listing
    store.close()
