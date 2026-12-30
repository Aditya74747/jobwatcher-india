"""Direct employer listings from the December 27 review of NOT-WATCHED.md."""

from pathlib import Path

import pytest

from jobwatcher import config, sources


@pytest.fixture(scope="module")
def boards():
    cfg = config.load(Path(__file__).resolve().parents[1] / "config.toml")
    return {c.name: c for c in cfg.companies}


def test_aiven_uses_card_location_and_id(boards, monkeypatch):
    page = """
    <a href="https://careers.aiven.io/openings/123?gh_jid=123">
      <p class="text-primary font-heading-sm!">Backend Engineer</p>
      <p class="font-body-md! text-secondary">Germany</p>
    </a>"""
    monkeypatch.setattr(sources, "get_text", lambda url, headers=None: page)
    job, = sources.fetch_jobs(boards["Aiven"])
    assert (job.id, job.title, job.location) == ("123", "Backend Engineer", "Germany")


