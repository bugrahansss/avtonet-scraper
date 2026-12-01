"""Scrape Avto.net car listings (price, year, mileage, engine) and listing specs with Python."""

from .client import AvtoNetScraper, ScrapeError
from .parser import DETAIL_FIELDS, LISTING_FIELDS, fix_text, parse_listing, parse_results, search_url

__version__ = "0.1.0"

__all__ = [
    "AvtoNetScraper",
    "ScrapeError",
    "DETAIL_FIELDS",
    "LISTING_FIELDS",
    "fix_text",
    "parse_listing",
    "parse_results",
    "search_url",
]
