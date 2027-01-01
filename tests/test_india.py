"""What makes this project different from its model: only India, only juniors, five fields, silent alerts."""

import json
import tomllib
from dataclasses import replace
from pathlib import Path

import pytest

from jobwatcher import cli, job_text, notify, watcher
from jobwatcher.alert_text import describe
from jobwatcher.config import Company, load
from jobwatcher.fields import degrees_named, years_asked
from jobwatcher.models import Job
from jobwatcher.store import Store

ROOT = Path(__file__).parent.parent


@pytest.fixture(scope="module")
def cfg():
    return load(ROOT / "config.toml")


@pytest.mark.parametrize("title,fields", [
    ("Software Engineer", "cs bca"), ("Graduate Software Engineer - 2026", "cs bca"), ("Machine Learning Engineer", "cs"), ("VLSI Design Engineer", "cs"),
    ("Desktop Support Engineer", "cs bca"), ("Web Developer", "cs bca"), ("Data Analyst", "cs bca"), ("Junior Java Developer", "cs bca"),
    ("Associate Legal Counsel", "law"), ("Paralegal", "law"), ("Contract Analyst", "law"), ("Company Secretary Trainee", "law"), ("Compliance Analyst", "law"),
    ("Mechanical Engineer", "mechanical"), ("CAD Design Engineer", "mechanical"), ("Production Engineer", "mechanical"), ("Diploma Engineer Trainee", "cs mechanical"),
    ("Graduate Engineer Trainee", "cs mechanical"), ("HVAC Engineer", "mechanical"),
    ("Accounts Executive", "bba"), ("HR Executive - Fresher", "bba"), ("Digital Marketing Executive", "bba"), ("Management Trainee", "bba"), ("Business Development Associate", "bba"),
    ("Financial Analyst", "bba"), ("Supply Chain Executive", "bba"), ("Operations Analyst", "bba"), ("Customer Success Associate", "bba"), ("Talent Acquisition Specialist", "bba"), ("Customer Service Delivery Advocate", "bba"), ("Cybersecurity Strategy Consultant", "cs"), ("Linux System Administration", "cs bca"),
])
def test_fields(cfg, title, fields):
    job = Job("1", title, "u", "Pune, India")
    assert cfg.filters.why_not(job) == ""
    assert " ".join(cfg.filters.topics_of(job)) == fields


@pytest.mark.parametrize("title,why", [
    ("Senior Software Engineer", "level"), ("Software Engineer II", "level"), ("SDE 2", "level"), ("Legal Manager", "level"), ("Lead Mechanical Engineer", "level"),
    ("Java Developer (3-5 yrs)", "level"), ("Software Engineering SMTS", "level"), ("Software Engineer Intern", "exclude"), ("Sales Engineer", "field"), ("Sous Chef - Banquet Sales", "field"), ("Assistant General Manager - Sales", "level"),
    ("Admission Counsellor", "field"), ("Counselor | Associate", "field"), ("Consultant TAX GCR Global Compliance & Reporting", "field"),
])
def test_dropped(cfg, title, why):
    assert cfg.filters.dropped_by(Job("1", title, "u", "Pune, India")) == why


@pytest.mark.parametrize("place,ok", [
    ("Bengaluru", True), ("Gangaikondan, TN, IN", True), ("Remote - India", True), ("Pune; London", True), ("IND - Hyderabad", True),
    ("Indianapolis, IN", False), ("Whitestown, IN", False), ("Bengaluru, IN", True), ("Hyderabad, IN, 500 032", True), ("Bengaluru, IND-29, IN, 560035", True), ("Chennai, TN, IN, 600113", True), ("Nashville, TN, 37201", False), ("IN - Bangalore", True), ("IN-Pune", True), ("Bloomington, IN, 47401", False), ("IN - Bloomington", False), ("Delhi, NY", False), ("Berlin, Germany", False), ("Remote", False), ("Punjab, Pakistan", False), ("Hyderabad, Pakistan", False), ("Weiterstadt", False),
])
def test_only_india(cfg, place, ok):
    assert cfg.filters.location_ok(place) is ok


@pytest.mark.parametrize("text,years", [
    ("0-2 years of experience in Java", 0), ("2-5 years of relevant experience", 2), ("3+ years of experience in Java and 1+ year with AWS", 3),
    ("Minimum of two years experience", 2), ("Freshers are welcome", 0), ("At least three (3) years of post-qualification experience", 3),
    ("For over 25 years we have practised", None), ("With over 12 years of experience in the market, we", None), ("up to 2 years of experience", 0),
    ("6-12 months of experience", 0), ("Not for freshers. 4 yrs exp in C++", 4), ("We offer a 2 year contract", None), ("LLB with 0–1 years PQE", 0),
    ("Experience 1-3 years, 5 years degree", 1), ("18 years of age or older, experience welcome", None), ("Entry level. 5 years of experience", 5), ("A great team.", None),
])
def test_years(text, years):
    assert years_asked(text) == years


@pytest.mark.parametrize("title,place,ok", [
    ("Software Engineer", "Bangalore, KA, IN", True), ("Software Engineer", "Navi Mumbai, Maharashtra, India", True), ("Software Engineer", "Coimbatore", True), ("Software Engineer", "Ahmedabad, Gujarat, India", True),
    ("Software Engineer", "Noida, India", False), ("Software Engineer", "Gurugram, HR, India", False), ("Software Engineer", "Kolkata; Pune", True), ("Software Engineer", "Gandhinagar, Gujarat, India", False),
    ("Software Engineer", "India", True), ("Software Engineer", "Karnataka, India", True), ("Software Engineer", "Kochi, Kerala, India", False),
    ("Software Engineer", "Remote - India", True), ("Software Engineer", "Jaipur, India, Remote", True), ("Software Engineer (Remote)", "Jaipur, India", True),
    ("Software Engineer", "Jaipur, India (Hybrid)", False), ("Software Engineer", "Remote - USA", False), ("Software Engineer", "Remote", False),
])
def test_only_the_wanted_towns_or_remote(cfg, title, place, ok):
    assert (cfg.filters.why_not(Job("1", title, "u", place)) == "") is ok


def test_degrees():
    assert degrees_named("B.E/B.Tech in Computer Science or MCA/BCA") == ["cs", "bca"]
    assert degrees_named("BA LLB from a recognised university") == ["law"]
    assert degrees_named("Work with LLMs and an LLM gateway") == []
    assert degrees_named("Diploma in Mechanical or Electrical") == ["mechanical"]


def test_the_ads_degrees_decide_for_an_open_title(cfg):
    trainee = Job("1", "Graduate Engineer Trainee", "u", "Pune, India")
    assert cfg.filters.topics_of(replace(trainee, degrees="mechanical")) == ["mechanical"]
    assert cfg.filters.topics_of(Job("1", "Graduate Trainee", "u", "Pune", degrees="law")) == ["law"]
    assert cfg.filters.topics_of(Job("1", "Machine Learning Engineer", "u", "Pune", degrees="cs bca")) == ["cs", "bca"]


def test_config_is_complete_and_silent_without_secrets(cfg):
    raw = tomllib.loads((ROOT / "config.toml").read_text(encoding="utf-8"))
    assert raw["notify"]["ntfy"]["enabled"] is True and notify.build(cfg.notify) == []
    assert all(v.startswith("env:") for v in raw["notify"]["ntfy"]["topics"].values())
    assert list(cfg.filters.topics) == ["cs", "bca", "law", "mechanical", "bba"] == list(raw["notify"]["ntfy"]["topics"])
    assert cfg.interval_minutes == 40 and cfg.notify_existing_on_first_run is False
    assert len(cfg.companies) > 500
    workflow = (ROOT / ".github/workflows/watch.yml").read_text(encoding="utf-8")
    for topic in raw["notify"]["ntfy"]["topics"].values():
        assert f"secrets.{topic[4:]}" in workflow


def test_each_field_has_its_own_channel(monkeypatch):
    table = {"ntfy": {"enabled": True, "topics": {"cs": "env:T_CS", "law": "env:T_LAW", "bca": "env:T_BCA"}}}
    monkeypatch.setenv("T_CS", "a")
    monkeypatch.setenv("T_LAW", "b")
    channels = notify.build(table)                     # no secret for BCA: silent, the others work
    assert [(c.topic_of, c.topic) for c in channels] == [("cs", "a"), ("law", "b")]
    sent = []
    monkeypatch.setattr(notify, "post_json", lambda server, payload, headers=None: sent.append((payload["topic"], payload["message"].splitlines()[0])))
    jobs = [Job("1", "Software Engineer", "u", "Pune", topics="cs bca"), Job("2", "Paralegal", "u", "Pune", topics="law")]
    assert notify.send_all(channels, "Acme", jobs) == []
    assert sent == [("a", "Software Engineer"), ("b", "Paralegal")]
    monkeypatch.setenv("T_BCA", "a")
    assert [c.topic_of for c in notify.build(table)] == ["cs", "law"]     # the same topic twice: one stays silent, no crash


def test_alert_text_says_the_experience():
    title, text = describe("Acme", Job("1", "Software Engineer", "u", "Pune, India", topics="cs", years=0))
    assert title == "🌱 Fresher / junior · Acme" and "Experience: freshers welcome" in text
    assert "Experience: not stated" in describe("Acme", Job("1", "Software Engineer", "u", "Pune, India", topics="cs"))[1]


JOBS = [Job("1", "Software Engineer", "https://x.test/1", "Pune, India"), Job("2", "Legal Counsel", "https://x.test/2", "Mumbai, India"),
        Job("3", "Software Engineer", "https://x.test/3", "Austin, TX"), Job("4", "Data Engineer", "https://x.test/4", ""), Job("5", "Paralegal", "https://x.test/5", "Chennai, India"), Job("6", "Software Engineer", "https://x.test/6", "Noida, India")]
TEXT = {"1": "0-1 years of experience", "2": "6+ years of experience", "5": "LLB. Great team."}


class Phone(notify.Notifier):
    name = "phone"

    def __init__(self):
        self.got = []

    def send(self, company, jobs):
        self.got += [(j.id, j.topics, j.years) for j in jobs]


def small(cfg, tmp_path, monkeypatch, jobs):
    listed = {"jobs": jobs}
    monkeypatch.setattr(watcher, "fetch_jobs", lambda c, **_: listed["jobs"])
    monkeypatch.setattr(watcher, "job_text", lambda c, j: TEXT.get(j.id, ""))
    monkeypatch.setattr(watcher, "page_location", lambda url: "")
    monkeypatch.setattr(watcher, "_with_page_details", lambda job, unread=None: job)
    small = replace(cfg, database=tmp_path / "x.db", market_log=None, companies=[Company("Acme", "greenhouse", {"board": "acme"}, cfg.filters)])
    return small, Store(small.database), listed


def test_first_round_saves_silently_then_new_jobs_alert(cfg, tmp_path, monkeypatch):
    c, store, listed = small(cfg, tmp_path, monkeypatch, [Job("0", "Java Developer", "https://x.test/0", "Pune, India")])
    phone = Phone()
    watcher.check_once(c, store, [phone], force_all=True)
    assert phone.got == [] and [j.id for _, _, j in store.open_jobs()] == ["0"]
    listed["jobs"] = [*listed["jobs"], *JOBS]
    result = watcher.check_once(c, store, [phone], force_all=True)
    assert sorted(phone.got) == [("1", "cs bca", 0), ("5", "law", None)]      # not 2 (6 years), 3 (USA) or 4 (no place)
    assert not result.lost
    assert sorted(j.id for _, _, j in store.open_jobs()) == ["0", "1", "5"]
    watcher.check_once(c, store, [phone], force_all=True)
    assert len(phone.got) == 2
    store.close()


def test_without_a_channel_nothing_counts_as_alerted(cfg, tmp_path, monkeypatch):
    c, store, listed = small(cfg, tmp_path, monkeypatch, [])
    watcher.check_once(c, store, [], force_all=True)
    listed["jobs"] = JOBS
    result = watcher.check_once(c, store, [], force_all=True)
    assert store.alerts("student", 60) == [] and sum(r["saved, alerts off"] for r in result.went.values()) == 2
    store.close()


def test_jobs_of_the_first_check_leave_the_page_once_their_text_asks_for_more(cfg, tmp_path, monkeypatch):
    c, store, _ = small(cfg, tmp_path, monkeypatch, JOBS)
    watcher.check_once(c, store, [], force_all=True)
    assert sorted(j.id for _, _, j in store.open_jobs()) == ["1", "5"]
    assert store.asked()["Acme", "2"][0] == 6
    store.close()


def test_an_unreadable_page_is_tried_again(cfg, tmp_path, monkeypatch):
    c, store, listed = small(cfg, tmp_path, monkeypatch, [])
    phone = Phone()
    watcher.check_once(c, store, [phone], force_all=True)
    listed["jobs"] = JOBS[:1]

    def broken(company, job):
        raise watcher.http.FetchError("timeout")
    monkeypatch.setattr(watcher, "job_text", broken)
    watcher.check_once(c, store, [phone], force_all=True)
    assert phone.got == []
    monkeypatch.setattr(watcher, "job_text", lambda c, j: "")
    watcher.check_once(c, store, [phone], force_all=True)
    assert [i for i, *_ in phone.got] == ["1"]
    store.close()


def test_pages_per_field(cfg, tmp_path, monkeypatch):
    c, store, _ = small(cfg, tmp_path, monkeypatch, JOBS)
    watcher.check_once(c, store, [], force_all=True)
    store.close()
    monkeypatch.setattr(cli, "load", lambda path: c)
    assert cli.main(["open", "--out", str(tmp_path / "OPEN.md"), "--json", str(tmp_path / "open-jobs.json")]) == 0
    assert "Software Engineer" in (tmp_path / "OPEN-CS.md").read_text(encoding="utf-8") and "Paralegal" not in (tmp_path / "OPEN-CS.md").read_text(encoding="utf-8")
    assert "Paralegal" in (tmp_path / "OPEN-LAW.md").read_text(encoding="utf-8")
    assert "| [BCA](OPEN-BCA.md) | 1 |" in (tmp_path / "OPEN.md").read_text(encoding="utf-8")
    listed = json.loads((tmp_path / "open-jobs.json").read_text(encoding="utf-8"))["jobs"]
    assert {(j["title"], *j["topics"]) for j in listed} == {("Software Engineer", "cs", "bca"), ("Paralegal", "law")}


def test_a_source_with_only_law_jobs_stands_on_the_law_page(cfg, tmp_path, monkeypatch):
    c, store, _ = small(cfg, tmp_path, monkeypatch, [Job("1", "Associate - Real Estate", "https://x.test/1", "Mumbai, India")])
    c.companies[0] = replace(c.companies[0], filters=replace(cfg.filters, only_topic="law"))
    watcher.check_once(c, store, [], force_all=True)
    store.close()
    monkeypatch.setattr(cli, "load", lambda path: c)
    assert cli.main(["open", "--out", str(tmp_path / "OPEN.md"), "--json", str(tmp_path / "open-jobs.json")]) == 0
    assert "Real Estate" in (tmp_path / "OPEN-LAW.md").read_text(encoding="utf-8")
    assert json.loads((tmp_path / "open-jobs.json").read_text(encoding="utf-8"))["jobs"][0]["topics"] == ["law"]


def test_a_new_field_finds_the_jobs_already_seen(cfg, tmp_path, monkeypatch):
    c, store, _ = small(cfg, tmp_path, monkeypatch, [Job("1", "HR Executive", "https://x.test/1", "Pune, India")])
    before = replace(cfg.filters, topics={k: v for k, v in cfg.filters.topics.items() if k != "bba"})
    old = replace(c, companies=[replace(c.companies[0], filters=before)])
    phone = Phone()
    watcher.check_once(old, store, [phone], force_all=True)
    assert store.open_jobs() == []
    watcher.check_once(c, store, [phone], force_all=True)
    assert [j.title for _, _, j in store.open_jobs()] == ["HR Executive"] and phone.got == []      # listed, but no flood of alerts
    store.close()


def test_text_of_the_big_systems(monkeypatch):
    asked = []
    answers = {"greenhouse": {"content": "&lt;p&gt;3+ years of experience&lt;/p&gt;"}, "lever": {"description": "Hi", "lists": [{"text": "You", "content": "<li>5 years of experience</li>"}]},
               "smartrecruiters": {"jobAd": {"sections": {"qualifications": {"text": "<li>2-4 years experience</li>"}}}}, "ocs.oracle": {"items": [{"ExternalQualificationsStr": "<li>1 year of experience</li>"}]}}
    monkeypatch.setattr(job_text, "get_json", lambda url: asked.append(url) or next(v for k, v in answers.items() if k in url))
    job = Job("7", "X", "https://stripe.com/jobs/search?gh_jid=99", "")
    for kind, options, years in [("greenhouse", {"board": "b"}, 3), ("lever", {"site": "s"}, 5), ("smartrecruiters", {"company": "c"}, 2),
                                 ("oracle", {"url": "https://a.ocs.oraclecloud.com/hcmUI/CandidateExperience/en/sites/CX_1/jobs"}, 1)]:
        assert years_asked(job_text.job_text(Company("A", kind, options, None), job)) == years
    assert asked[0].endswith("/boards/b/jobs/99") and "siteNumber=CX_1" in asked[3]


def test_report_names_the_fields_with_a_topic_but_never_the_topic(monkeypatch):
    from jobwatcher import notify
    monkeypatch.setenv("T_CS", " https://ntfy.sh/made-up-name/ \n")
    monkeypatch.setenv("T_BCA", "made-up-name")
    monkeypatch.delenv("T_LAW", raising=False)
    cfg = {"ntfy": {"enabled": False, "topics": {"cs": "env:T_CS", "bca": "env:T_BCA", "law": "env:T_LAW"}}}
    line = notify.topics_line(cfg)
    assert line == "Phone alerts are off. Fields with a topic: cs; secret missing or the same as another field's: bca, law"
    cfg["ntfy"]["enabled"] = True
    assert [(c.topic_of, c.topic) for c in notify.build(cfg)] == [("cs", "made-up-name")]
    assert notify.topics_line({}) == ""


def test_the_test_alert_reaches_every_field_and_names_it(monkeypatch, capsys):
    from argparse import Namespace

    from jobwatcher import cli
    sent = []
    monkeypatch.setattr(notify, "post_json", lambda server, payload, headers=None: sent.append((payload["topic"], str(payload))))
    fields = ["CS", "BCA", "LAW", "MECHANICAL", "BBA"]
    for f in fields:
        monkeypatch.setenv(f"JOBWATCHER_NTFY_{f}", f"made-up-{f}")
    args = Namespace(config=str(ROOT / "config.toml"))
    assert cli.cmd_test_notify(args) == 0
    assert [t for t, _ in sent] == [f"made-up-{f}" for f in fields]
    assert "Business Administration" in sent[4][1] and "OPEN-BBA.md" in sent[4][1]
    assert not any("Student job" in text for _, text in sent)
    monkeypatch.delenv("JOBWATCHER_NTFY_LAW")
    assert cli.cmd_test_notify(args) == 1 and "made-up" not in capsys.readouterr().out
