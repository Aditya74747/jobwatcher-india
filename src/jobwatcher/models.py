from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Job:
    """One job posting, as read from a company's career page."""

    id: str
    title: str
    url: str
    location: str = ""
    posted: str = ""
    # Optional extras (not stored): employer name for job-board sources that list many employers,
    # the listed occupation, and the search words that found the job.
    employer: str = field(default="", compare=False)
    category: str = field(default="", compare=False)
    tags: str = field(default="", compare=False)
    note: str = field(default="", compare=False)      # extra line for the alert, e.g. "reposted"
    fulltime: bool = field(default=False, compare=False)   # found for the full-time search (fulltime.toml)
    # Keep a board's listing time and a later edit separate from the original publication.
    board_posted: str = field(default="", compare=False)
    updated: str = field(default="", compare=False)
    indexed: str = field(default="", compare=False)  # first seen by an upstream index
    first_seen: str = field(default="", compare=False)
    observed_by: str = field(default="", compare=False)  # open lists only, undated first-check jobs
    earlier_listing: str = field(default="", compare=False)  # matching older board ID, never a new posting time
    # India: the fields it belongs to ("cs bca"), what its own text asks for (None: not said or not read) and the degrees it names.
    topics: str = field(default="", compare=False)
    years: int | None = field(default=None, compare=False)
    degrees: str = field(default="", compare=False)
