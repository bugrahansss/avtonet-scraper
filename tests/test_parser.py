"""Offline tests. Fixtures use fictional data only."""

import json
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest

from avtonet_scraper import (
    DETAIL_FIELDS,
    LISTING_FIELDS,
    AvtoNetScraper,
    ScrapeError,
    fix_text,
    parse_listing,
    parse_results,
    search_url,
)
from avtonet_scraper.parser import SEARCH_DEFAULTS, page_numbers

FIX = Path(__file__).parent / "fixtures"


def read(name):
    return (FIX / name).read_text(encoding="utf-8")


def test_results_cards():
    rows = parse_results(read("results_page.html"))
    assert [r["id"] for r in rows] == ["10000001", "10000002", "10000003", "10000004"]
    assert list(rows[0]) == LISTING_FIELDS
    top, new, discount, call = rows
    assert top["promoted"] and top["price_eur"] == 15400 and top["mileage_km"] == 182000
    assert (top["engine_ccm"], top["power_kw"], top["power_hp"]) == (1968, 110, 150)
    assert top["seller_type"] == "private" and top["dealer_id"] == ""
    assert new["condition"] == "new" and new["first_registration"] is None
    assert new["price_eur"] == 21843 and new["financing_price_eur"] == 20400
    assert new["seller_type"] == "dealer" and new["dealer_id"] == "99999"
    assert discount["price_eur"] == 13990 and discount["old_price_eur"] == 14590
    assert discount["financing_price_eur"] is None
    assert call["price_eur"] is None  # "Pokličite za ceno!"
    assert discount["gearbox"] == "ročni menjalnik"
    assert top["url"] == "https://www.avto.net/Ads/details.asp?id=10000001"


def test_double_encoded_page_is_repaired():
    # what render sometimes returns: UTF-8 bytes read as windows-1250
    broken = read("results_page.html").encode("utf-8").decode("cp1250", errors="replace")
    assert "Prevoženih" not in broken
    assert "Prevoženih" in fix_text(broken)
    assert parse_results(broken)[0]["mileage_km"] == 182000
    assert parse_results(broken)[2]["gearbox"] == "ročni menjalnik"


def test_listing_page():
    d = parse_listing(read("listing_page.html"))
    assert list(d) == DETAIL_FIELDS
    assert d["id"] == "10000001" and d["title"] == "Examplewagen Golf 2.0 TDI Example"
    assert d["price_eur"] == 15400 and d["owners"] == 2
    assert d["first_registration"] == "2017/5" and d["inspection_valid_until"] == "2026/11"
    assert (d["power_kw"], d["power_hp"], d["engine_ccm"]) == (110, 150, 1968)
    assert d["doors"] == 5 and d["consumption_l_100km"] == 5.5 and d["co2_g_km"] == 145
    assert d["location"] == "1000 Example City, Slovenija"
    assert d["equipment_count"] == 3
    text = json.dumps(d, ensure_ascii=False)
    assert "Jane" not in text and "040" not in text  # seller name and phone never returned


def test_challenge_page_rejected():
    assert parse_results(read("challenge_page.html")) == []
    with pytest.raises(ValueError):
        parse_listing(read("challenge_page.html"))


def test_search_url_has_every_field():
    q = parse_qs(urlparse(search_url("Volkswagen", "Golf", 3, price_max=20000, year_min=2015)).query, keep_blank_values=True)
    assert len(q) == len(SEARCH_DEFAULTS) == 80
    assert q["znamka"] == ["Volkswagen"] and q["model"] == ["Golf"] and q["stran"] == ["3"]
    assert q["cenaMax"] == ["20000"] and q["letnikMin"] == ["2015"] and q["presort"] == ["3"]


def test_page_numbers():
    assert page_numbers(read("results_page.html")) == [1, 2, 3]


class FakeResponse:
    def __init__(self, status, text):
        self.status_code, self.text = status, text


class FakeSession:
    def __init__(self, pages):
        self.pages, self.calls = pages, []

    def get(self, url, params=None, timeout=None):
        self.calls.append(params)
        target = params["url"]
        if "details.asp" in target:
            return FakeResponse(200, read("listing_page.html"))
        page = int(parse_qs(urlparse(target).query)["stran"][0])
        return FakeResponse(200, self.pages.get(page, "<html></html>"))


def renumber(html, offset):
    for i in range(1, 5):
        html = html.replace(f"1000000{i}", f"2{offset:03d}000{i}")
    return html


def test_search_paginates_dedupes_and_renders():
    base = read("results_page.html")
    pages = {1: base, 2: renumber(base, 2), 3: base}  # page 3 repeats page 1: stop
    session = FakeSession(pages)
    rows = AvtoNetScraper(token="x", delay=0, session=session).search("Examplewagen", "Golf", max_pages=5)
    assert len(rows) == 8
    assert all(c["render"] == "true" for c in session.calls)
    assert len(session.calls) == 3
    no_top = AvtoNetScraper(token="x", delay=0, session=FakeSession(pages)).search("Examplewagen", max_pages=1, include_promoted=False)
    assert all(not r["promoted"] for r in no_top) and len(no_top) == 3


def test_listing_by_id():
    d = AvtoNetScraper(token="x", delay=0, session=FakeSession({})).get_listing("10000001")
    assert d["url"] == "https://www.avto.net/Ads/details.asp?id=10000001"


def test_errors():
    class Bad:
        calls = 0

        def get(self, url, params=None, timeout=None):
            Bad.calls += 1
            return FakeResponse(403, "Just a moment...")

    with pytest.raises(ScrapeError) as err:
        AvtoNetScraper(token="x", delay=0, retries=2, session=Bad()).fetch("https://www.avto.net/")
    assert err.value.status_code == 403 and Bad.calls == 1


def test_token_required(monkeypatch):
    monkeypatch.delenv("SCRAPEDO_TOKEN", raising=False)
    with pytest.raises(ValueError):
        AvtoNetScraper()
