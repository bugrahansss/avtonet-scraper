"""Command line entry point.

    avtonet-scraper search Volkswagen Golf --pages 3 -f csv -o golf.csv
    avtonet-scraper listing 12345678 [ID or URL ...]
    avtonet-scraper listing -i golf.csv --limit 10 -f csv -o golf-specs.csv
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from typing import List, Optional

from . import __version__
from .client import TOKEN_ENV, AvtoNetScraper, ScrapeError
from .parser import DETAIL_FIELDS, LISTING_FIELDS


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="avtonet-scraper", description="Scrape Avto.net car listings into JSON or CSV.")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    s = sub.add_parser("search", help="Listings for a make and optional model")
    s.add_argument("make", help='Make as Avto.net spells it, e.g. "Volkswagen", "Škoda", "BMW"')
    s.add_argument("model", nargs="?", default="", help='Model, e.g. "Golf" (optional)')
    s.add_argument("--pages", type=int, default=3, help="Result pages to read (48 listings each)")
    s.add_argument("--price-min", type=int, default=0)
    s.add_argument("--price-max", type=int, default=999999)
    s.add_argument("--year-min", type=int, default=0)
    s.add_argument("--year-max", type=int, default=2090)
    s.add_argument("--km-max", type=int, default=9999999)
    s.add_argument("--no-promoted", action="store_true", help="Skip promoted TOP PONUDBA cards")

    d = sub.add_parser("listing", help="Specs and equipment for listing IDs or URLs")
    d.add_argument("ids", nargs="*")
    d.add_argument("-i", "--input", help="CSV with an 'id' or 'url' column, or a text file with one per line")
    d.add_argument("--limit", type=int, default=0)

    for p in (s, d):
        p.add_argument("-t", "--token", help=f"Scrape.do API token (default: ${TOKEN_ENV})")
        p.add_argument("--delay", type=float, default=10.0, help="Seconds between requests (robots.txt asks for 10)")
        p.add_argument("-f", "--format", choices=("json", "csv"), default="json")
        p.add_argument("-o", "--output", help="Write to this file instead of stdout")
    return parser


def _read_ids(args) -> List[str]:
    ids = list(args.ids)
    if args.input:
        with open(args.input, encoding="utf-8", newline="") as handle:
            if args.input.endswith(".csv"):
                for row in csv.DictReader(handle):
                    ids.append(row.get("url") or row.get("id") or "")
            else:
                ids.extend(line.strip() for line in handle if line.strip() and not line.startswith("#"))
    ids = [i for i in ids if i]
    return ids[: args.limit] if args.limit else ids


def _write(rows, fields, fmt, stream) -> None:
    if fmt == "csv":
        writer = csv.DictWriter(stream, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    else:
        json.dump(rows, stream, indent=2, ensure_ascii=False)
        stream.write("\n")


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        scraper = AvtoNetScraper(token=args.token, delay=args.delay)
    except ValueError as exc:
        print(exc, file=sys.stderr)
        return 2
    failures = 0
    if args.command == "search":
        fields = LISTING_FIELDS
        try:
            rows = scraper.search(args.make, args.model, args.pages, price_min=args.price_min, price_max=args.price_max,
                                  year_min=args.year_min, year_max=args.year_max, km_max=args.km_max,
                                  include_promoted=not args.no_promoted)
        except ScrapeError as exc:
            print(f"fail: {exc}", file=sys.stderr)
            return 1
    else:
        fields = DETAIL_FIELDS
        rows = []
        for item in _read_ids(args):
            try:
                rows.append(scraper.get_listing(item))
            except (ScrapeError, ValueError) as exc:
                failures += 1
                print(f"fail  {item}: {exc}", file=sys.stderr)
    print(f"{len(rows)} listings", file=sys.stderr)
    if args.output:
        with open(args.output, "w", encoding="utf-8", newline="") as handle:
            _write(rows, fields, args.format, handle)
    else:
        _write(rows, fields, args.format, sys.stdout)
    return 1 if failures and not rows else 0


if __name__ == "__main__":
    sys.exit(main())
