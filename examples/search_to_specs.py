"""Search Avto.net for a model, then pull full specs for the first N listings.

Usage:
    export SCRAPEDO_TOKEN=your_token
    python search_to_specs.py Volkswagen Golf 5
"""

import csv
import sys

from avtonet_scraper import DETAIL_FIELDS, LISTING_FIELDS, AvtoNetScraper, ScrapeError


def write(path, fields, rows):
    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def main(make: str, model: str = "", n: int = 5) -> None:
    scraper = AvtoNetScraper()  # reads SCRAPEDO_TOKEN, waits 10 s between requests
    cars = scraper.search(make, model, max_pages=2)
    write("avtonet-search.csv", LISTING_FIELDS, cars)
    print(f"Saved {len(cars)} listings to avtonet-search.csv")
    specs = []
    for car in cars[:n]:
        try:
            specs.append(scraper.get_listing(car["id"]))
        except (ScrapeError, ValueError) as exc:
            print(f"skip {car['id']}: {exc}")
    write("avtonet-specs.csv", DETAIL_FIELDS, specs)
    print(f"Saved specs for {len(specs)} listings to avtonet-specs.csv")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "Volkswagen", sys.argv[2] if len(sys.argv) > 2 else "", int(sys.argv[3]) if len(sys.argv) > 3 else 5)
