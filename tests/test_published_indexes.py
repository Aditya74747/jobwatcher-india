"""Exercise the production filter path with synthetic snapshots only."""
import hashlib
import io
from pathlib import Path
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


def indian(platform, rows, monkeypatch, tmp_path=None):
    now = datetime.now(timezone.utc)
    base = dict(title="Java Developer", company="Acme", location="Pune, MH, India", country_iso="IN", is_remote=None, posted_at=(now - timedelta(days=1, hours=6)).isoformat(),
                fetched_at=now.isoformat(), application_deadline=None, is_stale=False, ats_type=platform, experience="1", employment_type="FULL_TIME", description="B.Tech or BCA")
    monkeypatch.setattr(http, "get_json", lambda *a, **k: dict(generated_at=now.isoformat(), by_ats={platform: {"rows": len(rows)}}, stale_sources={}))
    monkeypatch.setattr(indexes, "_ats_rows", lambda *a: iter([{**base, **r} for r in rows]))
    return config.Company("Keka file", "ats_index", {"platform": platform}, config.load(Path(__file__).parent.parent / "config.toml").filters)


def keka(n, **more):
    return dict(global_id=f"keka:acme.keka.com:default:{n}", url=f"https://acme.keka.com/careers/jobdetails/{n}", **more)


def test_indian_files_keep_what_a_graduate_can_apply_for(monkeypatch):
    old = (datetime.now(timezone.utc) - timedelta(days=100)).isoformat()
    c = indian("keka", [keka(1), keka(2, experience="4"), keka(3, experience="0", description="At least 5 years of experience"), keka(4, experience="0", description="Great team"),
                        keka(5, country_iso="US"), keka(6, employment_type="INTERN"), keka(7, is_stale=True), keka(8, posted_at=old), keka(9, is_remote=True, location="Jaipur, India"),
                        dict(keka(10), url="https://evil.example/careers/jobdetails/10"), keka(11, experience="3", title="Trainee Engineer")], monkeypatch)
    jobs = sources.fetch_jobs(c)
    assert [(j.id.rsplit(":", 1)[-1], j.years) for j in jobs] == [("1", 1), ("4", None), ("9", 1), ("11", 3)] and jobs.gaps
    assert jobs[0].degrees == "cs bca" and jobs[0].employer == "Acme" and jobs[2].location == "Jaipur, India (Remote)"
    assert not watcher.is_old_posting(c, jobs[0])      # 30 hours: the file comes once a day


@pytest.mark.parametrize("platform, ident, url", [
    ("avature", "careers.ibm.com:142106", "https://careers.ibm.com/en_US/careers/JobDetail?jobId=142106"),
    ("avature", "synopsys.avature.net:19196", "https://synopsys.avature.net/careers/JobDetail/Staff-Engineer-19196/19196?businessTitle=Analyst"),
    ("bamboohr", "3dgsinc.bamboohr.com:99", "https://3dgsinc.bamboohr.com/careers/99"),
    ("career_site", "careers.epam.com:/en/vacancy/python-engineer-blt_en", "https://careers.epam.com/en/vacancy/python-engineer-blt_en"),
    ("cornerstone", "apollotyres.csod.com:2506", "https://apollotyres.csod.com/ux/ats/careersite/1/home/requisition/2506?c=apollotyres"),
    ("jazzhr", "K2r7", "https://crossboundary.applytojob.com/apply/jobs/details/K2r7"),
    ("rippling", "99f2-ac54", "https://ats.rippling.com/voiantcareers/jobs/99f2-ac54"),
    ("talentbrew", "careers.arm.com:1007", "https://careers.arm.com/job/bengaluru/modelling/33099/1007"),
    ("taleo_enterprise", "ieee:260429", "https://ieee.taleo.net/careersection/2/jobdetail.ftl?job=260429&lang=en"),
    ("workable", "F44E", "https://apply.workable.com/j/F44E"),
    ("apple", "200314122", "https://jobs.apple.com/en-us/details/200314122/in-technical-specialist"),
    ("dayforce", "accuris:CANDIDATEPORTAL:1797", "https://jobs.dayforcehcm.com/en-US/accuris/CANDIDATEPORTAL/jobs/1797"),
    ("gem", "am9icG9zdDrI", "https://jobs.gem.com/kriswork/am9icG9zdDrI"),
    ("jobvite", "jobs.jobvite.com/isg-one:o4QdBfws", "https://jobs.jobvite.com/isg-one/job/o4QdBfws?nl=1"),
    ("paradox", "careers.fedex.com:P25-1", "https://careers.fedex.com/full-stack-developer/job/P25-1"),
    ("recruiterflow", "recruiterflow.com/coinswitch:662", "https://recruiterflow.com/coinswitch/jobs/662"),
    ("taleo", "phe.tbe.taleo.net/EDUV6K:5034", "https://phe.tbe.taleo.net/phe02/ats/careers/v2/viewRequisition?org=EDUV6K&cws=38&rid=5034"),
    ("ukg", "01715107-92cd", "https://recruiting2.ultipro.com/ADV1023AVR/JobBoard/6051d363-03fe/OpportunityDetail?opportunityId=01715107-92cd"),
])
def test_files_of_the_other_hiring_systems(platform, ident, url, monkeypatch):
    day = (datetime.now(timezone.utc) - timedelta(days=1)).date().isoformat()
    row = dict(global_id=f"{platform}:{ident}", url=url, posted_at=day + "T00:00:00", experience=None)
    wrong = dict(row, global_id=f"{platform}:{ident}0")
    c = indian(platform, [row, wrong], monkeypatch)
    [job] = sources.fetch_jobs(c)
    assert job.url == url and job.posted == day and not watcher.is_old_posting(c, job)     # a bare day, without an hour


def test_ibm_ads_hide_the_experience_so_only_beginners_titles_count(monkeypatch):
    def ibm(n, title):
        return dict(global_id=f"avature:careers.ibm.com:{n}", url=f"https://careers.ibm.com/en_US/careers/JobDetail?jobId={n}", title=title, company="IBM", experience=None)
    c = indian("avature", [ibm(1, "Application Developer-SAP ABAP HANA"), ibm(2, "Graduate Trainee Developer")], monkeypatch)
    assert [j.title for j in sources.fetch_jobs(c)] == ["Graduate Trainee Developer"]


@pytest.mark.parametrize("platform, ident, url", [
    ("brassring", "25008/355056", "https://jobs.ubs.com/TGnewUI/Search/home/HomeWithPreLoad?partnerid=25008&siteid=5131&PageType=JobDetails&jobid=355056"),
    ("comeet", "06.004/8A.25C", "https://coralogix.com/careers/co/gurugram/8A.25C/consultant/all/?t=1796881448065#apply"),
    ("comeet", "D3.003/59.77C", "https://www.ceragon.com/about-ceragon/careers/director-sourcing-59-77c"),
    ("comeet", "71.00A/17.573", "https://corporate.solaredge.com/en/careers/open-positions?position=comeet-17573"),
    ("jobvite", "jobs.jobvite.com/acme:o4Q", "https://jobs.jobvite.com/acme/job/o4Q"),
    ("meta", "1045686578504912", "https://www.metacareers.com/jobs/1045686578504912/"),
    ("recruiterbox", "fk0z3kf", "https://allendigital.hire.trakstar.com/jobs/fk0z3kf/"),
    ("tesla", "273437", "https://www.tesla.com/careers/search/job/dft-engineer-273437"),
    ("ycombinator", "113087", "https://www.ycombinator.com/companies/adalat-ai/jobs/1cL4JjJ-full-stack-engineer"),
])
def test_files_without_days_count_a_job_as_new_when_it_appears(platform, ident, url, monkeypatch):
    c = indian(platform, [dict(global_id=f"{platform}:{ident}", url=url, posted_at=None)], monkeypatch)
    [job] = sources.fetch_jobs(c)
    assert job.url == url and job.posted == "" and not watcher.is_old_posting(c, job)
    dated = indian("keka", [keka(1, posted_at=None), keka(2)], monkeypatch)      # elsewhere a missing day is a fault
    assert [j.id.rsplit(":", 1)[-1] for j in sources.fetch_jobs(dated)] == ["2"]


def test_a_zoho_job_read_directly_too_alerts_once(monkeypatch, tmp_path):
    url = "https://acme.zohorecruit.in/jobs/Careers/25955000629391510"
    [job] = sources.fetch_jobs(indian("zoho_recruit", [dict(global_id="zoho_recruit:25955000629391510", url=url)], monkeypatch))
    store = Store(tmp_path / "z.db")
    store.record("Acme", [Job("25955000629391510", job.title, url)])
    assert store.seen_elsewhere("Employers on Zoho", job) == "Acme"
    store.close()


def test_amazons_indian_jobs_for_beginners(monkeypatch):
    def amazon(n, title, **more):
        return dict(global_id=f"amazon:{n}", url=f"https://www.amazon.jobs/en/jobs/{n.partition('@')[0]}/x-y", title=title, company="Amazon", **{"experience": None, **more})
    day = datetime.now(timezone.utc).date().isoformat() + "T00:00:00"
    c = indian("amazon", [amazon("1", "Data Engineer I, Alexa", posted_at=day), amazon("2@loc1", "IT Support Associate", posted_at=day), amazon("3", "Data Scientist", posted_at=day),
                          amazon("4", "Business Analyst II", posted_at=day), amazon("5", "Support Engineer", description="1 year of experience", posted_at=day),
                          amazon("6", "Data Engineer I", country_iso="US", posted_at=day)], monkeypatch)
    c.options["country"] = "in"
    jobs = sources.fetch_jobs(c)
    assert [j.title for j in jobs] == ["Data Engineer I, Alexa", "IT Support Associate", "Support Engineer"]
    assert indexes.reads_india(c) and not watcher.is_old_posting(c, jobs[0])


def test_days_with_an_hour_but_no_time_zone_are_read(monkeypatch):
    when = (datetime.now(timezone.utc) - timedelta(days=3)).replace(tzinfo=None).isoformat()
    [job] = sources.fetch_jobs(indian("keka", [keka(1, posted_at=when)], monkeypatch))
    assert job.posted[:10] == when[:10]


def test_only_the_rows_of_one_country_are_unpacked(monkeypatch):
    out = io.BytesIO()
    pq.write_table(pa.table({"global_id": ["a", "b", "c"], "country_iso": ["IN", None, "US"]}), out)
    data = out.getvalue()
    monkeypatch.setattr(http, "request", lambda *a, **k: data)
    info = dict(parquet=indexes.STAPPLY + "x/jobs.parquet", parquet_size_bytes=len(data), parquet_sha256=hashlib.sha256(data).hexdigest(), rows=3)
    assert [r["global_id"] for r in indexes._ats_rows("x", info, ["global_id", "country_iso"], "IN")] == ["a"]


def test_darwinbox_days_and_pages_never_opened(monkeypatch, tmp_path):
    day = datetime.now(timezone.utc).replace(hour=18, minute=30, second=0, microsecond=0) - timedelta(days=2)
    c = indian("darwinbox", [dict(global_id="darwinbox:a1b2c3", url="https://acme.darwinbox.in/ms/candidate/careers/a1b2c3", posted_at=day.isoformat(), experience=0, description="Freshers are welcome")], monkeypatch)
    [job] = sources.fetch_jobs(c)
    assert job.posted == (day + timedelta(days=1)).date().isoformat() and job.years == 0
    monkeypatch.setattr(watcher, "job_text", lambda *a: pytest.fail("a link of the file was opened"))
    store = Store(tmp_path / "x.db")
    store.record(c.name, [job])
    watcher.note_open(store, c, [job], first_run=True)
    assert store.asked()[c.name, job.id] == (0, "")
    assert watcher.read_asks(store, [c], None) == 0
    store.close()
