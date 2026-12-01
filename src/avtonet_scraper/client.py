"""Fetch Avto.net pages through the Scrape.do API.

Avto.net sits behind a Cloudflare JavaScript challenge. A plain ``requests`` call
gets HTTP 403 and a "Just a moment..." page. Through Scrape.do a plain request or
``super=true`` fails (502), because the challenge needs a browser; ``render=true``
returns the real page (HTTP 200, 5 credits).

Avto.net's robots.txt asks for a 10 second crawl delay, so the client waits
``delay`` seconds between requests by default.
"""

from __future__ import annotations

import os
import time
from typing import Iterator, List, Optional

import requests

from .parser import listing_url, page_numbers, parse_listing, parse_results, search_url

API_URL = "https://api.scrape.do/"
TOKEN_ENV = "SCRAPEDO_TOKEN"


class ScrapeError(RuntimeError):
    """Raised when a page cannot be fetched."""

    def __init__(self, message: str, status_code: Optional[int] = None):
        super().__init__(message)
        self.status_code = status_code


class AvtoNetScraper:
    """Search results and listing pages from Avto.net.

    >>> scraper = AvtoNetScraper(token="YOUR_SCRAPEDO_TOKEN")
    >>> cars = scraper.search("Volkswagen", "Golf", max_pages=2)
    """

    def __init__(
        self,
        token: Optional[str] = None,
        delay: float = 10.0,
        timeout: float = 150.0,
        retries: int = 2,
        session: Optional[requests.Session] = None,
    ):
        self.token = token or os.environ.get(TOKEN_ENV, "")
        if not self.token:
            raise ValueError(f"A Scrape.do API token is required. Pass token=... or set {TOKEN_ENV}.")
        self.delay = max(0.0, delay)
        self.timeout = timeout
        self.retries = max(0, retries)
        self.session = session or requests.Session()
        self._last = 0.0

    def fetch(self, url: str) -> str:
        """Return the rendered HTML of ``url``. Anything but a 200 is an error."""
        params = {"token": self.token, "url": url, "render": "true"}
        last_error: Optional[ScrapeError] = None
        for attempt in range(self.retries + 1):
            wait = self.delay - (time.monotonic() - self._last)
            if self._last and wait > 0:
                time.sleep(wait)
            self._last = time.monotonic()
            try:
                response = self.session.get(API_URL, params=params, timeout=self.timeout)
            except requests.RequestException as exc:
                last_error = ScrapeError(f"Request failed: {exc}")
            else:
                if response.status_code == 200 and response.text:
                    return response.text
                last_error = ScrapeError(f"Request failed with status {response.status_code}", response.status_code)
                if 400 <= response.status_code < 500 and response.status_code != 429:
                    break
            if attempt < self.retries:
                time.sleep(2 * (attempt + 1))
        assert last_error is not None
        raise last_error

    def iter_search(
        self,
        make: str,
        model: str = "",
        max_pages: int = 5,
        price_min: int = 0,
        price_max: int = 999999,
        year_min: int = 0,
        year_max: int = 2090,
        km_max: int = 9999999,
        include_promoted: bool = True,
    ) -> Iterator[dict]:
        """Listings for a make (and model), 48 per page, newest first.

        The first page also carries promoted "TOP PONUDBA" cards; they are flagged
        with ``promoted=True`` and every listing is returned once.
        """
        seen = set()
        for page in range(1, max_pages + 1):
            html = self.fetch(search_url(make, model, page, price_min, price_max, year_min, year_max, km_max))
            rows = parse_results(html)
            fresh = [r for r in rows if r["id"] not in seen]
            if not fresh:
                return
            for row in fresh:
                seen.add(row["id"])
                if include_promoted or not row["promoted"]:
                    yield row
            if page >= max(page_numbers(html) or [page]):
                return

    def search(self, make: str, model: str = "", max_pages: int = 5, **filters) -> List[dict]:
        return list(self.iter_search(make, model, max_pages, **filters))

    def get_listing(self, id_or_url) -> dict:
        """Specs, location and equipment of one listing (an id or a details.asp URL)."""
        url = str(id_or_url)
        if not url.startswith("http"):
            url = listing_url(url)
        return parse_listing(self.fetch(url), url)
