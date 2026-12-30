"""Places outside Germany that no word list knew (2026-12-25: alerts from Auckland, Beograd, "suchen" and "Clear")."""

from pathlib import Path

import pytest

from jobwatcher import sources
from jobwatcher.config import load
from jobwatcher.models import Job
from jobwatcher.store import Store

ROOT = Path(__file__).parent.parent


@pytest.fixture()
def cfg(monkeypatch):
    monkeypatch.setenv("JOBWATCHER_NTFY_TOPIC", "test")
    return load(ROOT / "config.toml")


def passes(filters, *places):
    return [p for p in places if filters.location_ok(p) and filters.abroad_ok(Job("1", "Werkstudent Data", "u", p))]


def test_country_codes_and_us_states_are_read(cfg):
    assert passes(cfg.filters, "Auckland, NZ", "Auckland", "Beograd, , Serbia", "Belgrade, RS, Remote", "Bien Hoa, VN", "Buffalo NY",
                  "Kitchener ON", "Tewkesbury GBR", "Winnersh, Berkshire, RG41 5TP", "Green Bay WI", "WI-Sun Prairie", "CHN Hebei Shijiazhuang", "Puchong, 10, MY",
                  "Nova Lima, BRA", "Fairfax, Iowa, 52228", "IE", "NL Boxmeer JP", "ES-Hub", "Wilmington, DE", "Shah Alam, Selangor, Maleisië") == []


def test_a_search_form_is_no_place(monkeypatch):
    def place(text):
        monkeypatch.setattr(sources, "get_text", lambda url, headers=None: f"<html><body>{text}</body></html>")
        return sources.page_location("u")
    assert place("<label>Nach Standort suchen</label>") == ""
    assert place("<b>Search by Location</b><a>Clear</a><b>Search by Location</b><a>Show More Options</a><p>LOCATION: Barasoain, ES, 31395</p>"
                 ) == "Barasoain, ES, 31395"
    assert place("<p>Some offers may vary by location. ** Hybrid working</p>") == ""
    assert place("<p>Standort: Halle (Saale)</p><p>Standort: Weiterstadt</p>") == "Weiterstadt"   # brackets: as before


@pytest.mark.parametrize("html, want", [
    ("<li>Unsere Standorte und Divisionen</li><p>ARBEITSORT: <b>München / Deutschland</b></p>", "München / Deutschland"),
    ("<a>Search By Location</a><a>Join Talent Community</a><b>Location: </b><span>Korntal-Munchingen, DE</span>", "Korntal-Munchingen, DE"),
    ("<p>Praktikum am Standort Köln für einen Zeitraum von 6 Monaten</p>", "Köln"), ("<p>Einsatzort ist Wuppertal / Laaken</p>", "Wuppertal / Laaken"),
    ("<p>für unseren Standort in Föhren . Die Position</p>", "Föhren"), ("<p>Der Arbeitsort befindet sich in Luzern in unmittelbarer Nähe zum See.</p>", "Luzern"),
    ("<p>an über 100 Standorten fokussieren wir uns auf die Branchen Tech</p>", ""), ("<p>Ein Standort in zentraler Lage</p>", ""), ("<p>Central location near the Ostbahnhof station</p>", ""),
    ("<p>work location, as well as degree type and education</p>", ""), ("<p>Standort der Stelle: </p><p>Luxemburg</p>", "Luxemburg"), ("<p>Location: Carmel, IN, US, 46032</p>", "Carmel, IN, US, 46032"),
    ("<li>Standorte</li><li>Energiemanagement</li><p>Standort</p><p>Mannheim</p>", "Mannheim"), ("<b>Location:</b><i>Teams</i>", ""),
    ("<b>Standort:</b><i>Mein EY</i><b>Ort</b>", ""), ("<b>Lieu :</b><i>Réinitialiser</i>", ""), ("<b>Standort:</b><i>Bad Homburg</i>", "Bad Homburg"),
    ("<h4>Standorte</h4><a>Augsburg</a><a>Berlin</a>", ""), ("<p>Standort Frankfurt am Main</p>", "Frankfurt am Main"), ("<p>Location</p><p>Only a 2-minute walk from the station</p>", ""),
])
def test_a_sentence_or_a_menu_is_no_place(monkeypatch, html, want):
    monkeypatch.setattr(sources, "get_text", lambda url, **kw: html)
    monkeypatch.setattr(sources, "final_url", lambda url: url)
    assert sources.page_location("https://jobs.example/1") == want


def test_the_address_of_the_job_comes_before_a_sentence():
    page = "<p>an unserem Standort Stuttgart und Mannheim</p>"
    assert sources._location_on(page, {}, "Meppen, Germany") == "Meppen, Germany"
    assert sources._location_on("<p>Standort: Rastatt</p>", {}, "Meppen, Germany") == "Rastatt"


@pytest.mark.parametrize("before", [1, 2])
def test_wrong_places_are_forgotten_once(tmp_path, before):
    store = Store(tmp_path / "x.db")
    store.db.execute(f"PRAGMA user_version = {before}")
    for i, place in enumerate(["Energiemanagement", "Köln", "", "Berlin, Germany"]):
        store.note_facts("A", str(i), place, "")
    assert (store.forget_wrong_places(sources.is_place), store.forget_wrong_places(sources.is_place)) == (1, 0)
    assert [r[0] for r in store.db.execute("SELECT job_id FROM page_facts ORDER BY 1")] == ["1", "2", "3"]
    store.close()
