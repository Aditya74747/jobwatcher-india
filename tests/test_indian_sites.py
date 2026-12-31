"""Infosys, Zoho Recruit, the four law sources, and a place that stands in several XML elements. No network."""

import html
import json
from dataclasses import replace
from pathlib import Path

import pytest

from jobwatcher import indian_sites, job_text, sources
from jobwatcher.config import Company, ConfigError, load
from jobwatcher.fields import years_asked
from jobwatcher.http import FetchError
from jobwatcher.models import Job

ROOT = Path(__file__).parent.parent


@pytest.fixture(scope="module")
def filters():
    return load(ROOT / "config.toml").filters


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    monkeypatch.setattr(indian_sites, "_texts", {})


def infosys_row(code, title, low, town="PUNE   "):
    return {"referenceCode": code, "postingTitle": title, "minExperienceLevel": str(low), "location": town, "country": "India", "sourceId": "1",
            "createdOn": "2026-12-30T12:17:47.7608", "educationalRequirement": "BTech,MCA", "postingDescription": "<p>Build things</p>"}


def test_infosys_keeps_only_jobs_for_juniors(monkeypatch, filters):
    monkeypatch.setattr(indian_sites, "get_json", lambda url: [infosys_row("A-1", "Java Developer", 1), infosys_row("A-2", "Java Developer", 5)])
    c = Company("Infosys", "infosys", {}, filters)
    [job] = sources.fetch_jobs(c)
    assert (job.id, job.location, job.posted) == ("A-1", "Pune, India", "2026-12-30") and "jobReferenceCode=A-1" in job.url
    saved = Job("A-1", job.title, job.url, job.location)            # as the database gives it back, without the text
    assert years_asked(job_text.job_text(c, saved)) == 1
    monkeypatch.setattr(indian_sites, "get_json", lambda url: {"error": "x"})
    with pytest.raises(FetchError):
        sources.fetch_jobs(c)


def zoho_page(rows):
    return f'<input type="hidden" value="{html.escape(json.dumps(rows))}" id="jobs"><input value="{{}}" id="meta">'


def test_zoho(monkeypatch, filters):
    rows = [{"id": "11", "Posting_Title": "Python Developer", "City": "Chennai", "State": "Tamil Nadu", "Country": "India", "Remote_Job": False, "Work_Experience": "1-3 years", "Date_Opened": "2026-12-20", "Job_Description": "Code...", "Publish": True},
            {"id": "12", "Posting_Title": "Data Analyst", "City": None, "Country1": "India", "Remote_Job": True, "Work_Experience": "None"},
            {"id": "13", "Posting_Title": "Hidden", "Publish": False}]
    pages = {"https://acme.zohorecruit.in/jobs/Careers": zoho_page(rows),
             "https://acme.zohorecruit.in/jobs/Careers/12": r"<script>var jobs = JSON.parse('[{\x22id\x22:\x2212\x22,\x22Job_Description\x22:\x22<p>We need 4\\u20135 years of experience, it\x27s high\-end<\/p>\x22}]');</script>"}
    monkeypatch.setattr(indian_sites, "get_text", lambda url: pages[url])
    monkeypatch.setattr(job_text, "get_text", lambda url: pages[url])
    c = Company("Acme", "zoho", {"url": "https://acme.zohorecruit.in/jobs/Careers/"}, filters)
    one, two = sources.fetch_jobs(c)
    assert (one.location, one.posted, one.url) == ("Chennai, Tamil Nadu, India", "2026-12-20", "https://acme.zohorecruit.in/jobs/Careers/11")
    assert two.location == "Remote - India" and filters.matches(two)
    assert years_asked(job_text.job_text(c, replace(one, category=""))) == 1      # from the list
    assert years_asked(job_text.job_text(c, two)) == 4                            # from its own page
    pages[c.options["url"].rstrip("/")] = zoho_page([])
    assert sources.fetch_jobs(c) == []
    pages[c.options["url"].rstrip("/")] = "<h1>Sorry</h1>"
    with pytest.raises(FetchError):
        sources.fetch_jobs(c)


@pytest.mark.parametrize("text,parts", [
    ("DSA Legal is looking to hire Senior Associates and Associates in New Delhi", ("Associates", "DSA Legal", "New Delhi")),
    ("Anirudh Associates is looking to hire Associates/Senior Associates in Bangalore", ("Associates", "Anirudh Associates", "Bangalore")),
    ("Alpha Legal is looking to hire Senior Associates in Delhi", ("Senior Associates", "Alpha Legal", "Delhi")),
    ("MCIA looking to hire Deputy Registrar", ("Deputy Registrar", "MCIA", "")),
    ("Our jobs", ("Our jobs", "", "")),
])
def test_bar_and_bench_headlines(text, parts):
    assert indian_sites.law_title(text, indian_sites._HIRES) == parts


@pytest.mark.parametrize("text,parts", [
    ("Team Member Vacancy At Kotak Mahindra Bank Limited [Mumbai; Apply Now]", ("Team Member", "Kotak Mahindra Bank Limited", "Mumbai")),
    ("Multiple Vacancies At National Commission For Safai Karamcharis, New Delhi", ("Multiple vacancies", "National Commission For Safai Karamcharis, New Delhi", "")),
])
def test_livelaw_headlines(text, parts):
    assert indian_sites.law_title(text, indian_sites._VACANCY) == parts


def law(filters, form):
    return Company("Law", "law_jobs", {"url": "https://law.test/jobs", "format": form}, replace(filters, only_topic="law"))


def test_law_sources_need_no_law_word_in_the_title(monkeypatch, filters):
    page = "".join(f'<a href="/job-updates/{slug}"><img></a><a href="/job-updates/{slug}">{text}</a><a href="/job-updates/{slug}">Teaser text of the job</a>' for slug, text in [
        ("team-member-1", "Team Member Vacancy At Kotak Mahindra Bank Limited [Mumbai; Apply Now]"), ("multiple-2", "Multiple Vacancies At National Commission, New Delhi"),
        ("prosecutor-3", "Public Prosecutor Vacancy At Kachchh District, Gujarat")])
    monkeypatch.setattr(indian_sites, "get_text", lambda url: page)
    c = law(filters, "livelaw")
    jobs = sources.fetch_jobs(c)
    assert [(j.title, j.employer) for j in jobs][0] == ("Team Member", "Kotak Mahindra Bank Limited") and jobs[0].url == "https://law.test/job-updates/team-member-1"
    assert [c.filters.matches(j) and bool(j.location) for j in jobs] == [True, False, False]     # Delhi is out; "Gujarat" alone names no town, its page decides
    assert c.filters.topics_of(jobs[0]) == ["law"] and not filters.matches(jobs[0])
    monkeypatch.setattr(indian_sites, "get_text", lambda url: "<p>Maintenance</p>")
    with pytest.raises(FetchError):
        sources.fetch_jobs(c)
    with pytest.raises(ConfigError):
        sources.fetch_jobs(law(filters, "other"))


def post(title, teaser, *groups):
    return (f"<item><title>{title}</title><link>https://law.test/{len(title)}-{len(teaser)}/</link><pubDate>Wed, 30 Dec 2026 06:55:56 +0000</pubDate>"
            + "".join(f"<category><![CDATA[{g}]]></category>" for g in groups) + f"<description><![CDATA[<p>{teaser}</p>]]></description></item>")


def test_law_blogs_name_town_and_years_in_the_teaser(monkeypatch, filters):
    feed = "<rss xmlns:a='x' xmlns:a='x'>" + "".join([      # Lexibal's feed really repeats an attribute, which no XML reader takes
        post("Legal Executive at Rentokil PCI [PQE 1-3 Yrs; Recovery]: Apply Now!", "Rentokil PCI seeks a Legal Executive for its Goregaon West office in Mumbai. About Rentokil PCI It has offices in Pune.", "Legal Jobs"),
        post("Associate / Senior Associate at Talwar &#038; Co [PIE]: Apply Now!", "A role in Hyderabad and Bangalore for lawyers with 0-2 years of experience.", "Legal Jobs"),
        post("Associate at Hidden Town LLP: Apply Now!", "For law graduates.", "Legal Jobs"),
        post("Online Internship Opportunity at Aerie Law [Jan-April 2027]: Apply Now!", "In Mumbai.", "Legal Jobs"),
        post("Assistant Professor at Amity University Mumbai: Apply Now!", "In Mumbai.", "Legal Jobs", "Jobs in Colleges"),
        post("Refund at a Shop? Know Your Rights", "In Mumbai.", "Subject-wise Law Notes")]) + "</rss>"
    monkeypatch.setattr(indian_sites, "get_text", lambda url: feed)
    c = law(filters, "lawbhoomi")
    jobs = sources.fetch_jobs(c)
    assert [(j.title, j.employer, j.location) for j in jobs] == [
        ("Legal Executive", "Rentokil PCI", "Mumbai, India"), ("Associate", "Talwar & Co", "Hyderabad, Bangalore, India"), ("Associate", "Hidden Town LLP", "")]
    assert jobs[0].posted.startswith("2026-12-30") and [years_asked(job_text.job_text(c, j)) for j in jobs[:2]] == [1, 0]
    feed = "<rss>" + post("Legal Job: Junior Advocate at Justora Legal, Pune [Freshers; Hybrid]: Apply by January 7!", "Drafting.", "Opportunities") + post("6 Legal Associate Jobs in India at JSA and More", "Many.", "Opportunities") + "</rss>"
    [job] = sources.fetch_jobs(law(filters, "lexibal"))
    assert (job.title, job.employer, job.location) == ("Junior Advocate", "Justora Legal, Pune", "Pune, India")
    feed = "<rss></rss>"
    with pytest.raises(FetchError):
        sources.fetch_jobs(c)


def test_king_stubb_and_elp(monkeypatch, filters):
    block = ('<div id="_toggle-61-30-1" class="oxy-toggle "><h3><span>{}</span></h3><a href="mailto:x">APPLY</a><h3>PQE (Years of Experience) -&nbsp;<span>{}</span></h3>'
             '<span><ul><li>Drafting</li></ul></span><div><span>{}</span></div></div>')
    monkeypatch.setattr(indian_sites, "get_text", lambda url: "<h1>Vacancies</h1>" + block.format("Associate - Real Estate", "1-3", "Hyderabad") + block.format("Associate - Litigation", "3-5", "Chennai"))
    c = law(filters, "kingstubb")
    jobs = sources.fetch_jobs(c)
    assert [(j.id, j.location) for j in jobs] == [("associate-real-estate-hyderabad", "Hyderabad"), ("associate-litigation-chennai", "Chennai")]
    assert [years_asked(job_text.job_text(c, replace(j, category=""))) for j in jobs] == [1, 3]
    monkeypatch.setattr(indian_sites, "get_text", lambda url: '<a href="https://law.test/current-openings/direct-tax-associate-pune/">View Job</a>')
    [job] = sources.fetch_jobs(law(filters, "elp"))
    assert (job.title, job.location) == ("Direct Tax Associate Pune", "Pune, India")


def test_a_place_in_several_xml_elements(monkeypatch, filters):
    monkeypatch.setattr(sources, "request", lambda url: b"<source><job><title>QA Engineer</title><url>https://x.test/1</url><city>Pune</city><state></state><country>India</country><nr>7</nr></job></source>")
    [job] = sources.fetch_jobs(Company("C", "xmljobs", {"url": "u", "fields": {"location": ["city", "state", "country"], "id": "nr"}}, filters))
    assert (job.id, job.location) == ("7", "Pune, India")


CARDS = """<a href="/careers">Careers</a>
<a href="/careers/qa-engineer-irc12/"><span>Pune</span><span>India</span><h4>QA Engineer</h4></a>
<a href="/careers/java-developer/">Apply Now</a><h3>Site Engineer</h3><p>Details</p><a href="/careers/77/">Apply here</a>
<a href="/careers/qa-engineer-irc12/">Read more</a>"""


def test_own_page_names_jobs_by_card_address_or_heading(monkeypatch, filters):
    monkeypatch.setattr(indian_sites, "get_text", lambda url: CARDS)
    options = {"url": "https://firm.test/careers", "link_pattern": r"/careers/[\w-]+/$", "title_part": -1, "location": "Chennai, India"}
    jobs = sources.fetch_jobs(Company("F", "own_page", options, filters))
    assert [(j.title, j.location) for j in jobs] == [("QA Engineer", "Pune, India"), ("Java Developer", "Chennai, India"), ("Site Engineer", "Chennai, India")]
    assert jobs[0].url == "https://firm.test/careers/qa-engineer-irc12/"
    monkeypatch.setattr(indian_sites, "get_text", lambda url: "<p>We are moving</p>")
    with pytest.raises(FetchError):
        sources.fetch_jobs(Company("F", "own_page", options, filters))


def test_own_page_reads_every_page_of_a_list(monkeypatch, filters):
    asked = []

    def page(url):
        asked.append(url)
        number = min(len(asked), 3)       # after its last page the site shows that page again
        return f'<a href="/job/{number}-developer/">Developer {number}</a>'
    monkeypatch.setattr(indian_sites, "get_text", page)
    jobs = sources.fetch_jobs(Company("F", "own_page", {"url": "https://firm.test/p/{page}/", "link_pattern": "/job/"}, filters))
    assert [j.title for j in jobs] == ["Developer 1", "Developer 2", "Developer 3"]
    assert asked == [f"https://firm.test/p/{n}/" for n in (1, 2, 3, 4)]


def test_only_known_fields_can_be_a_companys_topic(tmp_path):
    text = '[topics.law]\nwords = ["legal"]\n[[company]]\nname = "A"\ntype = "zoho"\nurl = "https://a.test"\ntopic = "{}"\n'
    (tmp_path / "a.toml").write_text(text.format("law"), encoding="utf-8")
    assert load(tmp_path / "a.toml").companies[0].filters.only_topic == "law"
    (tmp_path / "a.toml").write_text(text.format("medicine"), encoding="utf-8")
    with pytest.raises(ConfigError):
        load(tmp_path / "a.toml")
