# avtonet-scraper

[![PyPI](https://img.shields.io/pypi/v/avtonet-scraper)](https://pypi.org/project/avtonet-scraper/)
[![Python](https://img.shields.io/pypi/pyversions/avtonet-scraper)](https://pypi.org/project/avtonet-scraper/)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

A Python scraper for [Avto.net](https://www.avto.net), Slovenia's largest car marketplace. Two jobs:

- **Search results:** every listing for a make and model, 48 per page, with price, discount and financing price, first registration, mileage, fuel, gearbox, engine size and power, new/used, dealer or private seller, and whether the card is a paid "TOP PONUDBA" promotion.
- **Listing pages:** owners, production year, technical inspection date, body type, doors, colour, interior, viewing location, consumption, emission class, CO2 and the full equipment list.

Seller names and phone numbers are never extracted. Output as Python dicts, JSON or CSV.

```bash
pip install avtonet-scraper
```

## Why a plain request fails

Avto.net sits behind a Cloudflare JavaScript challenge:

| Request | Status | Body |
| --- | --- | --- |
| `requests`, Chrome user agent | 403 | "Just a moment..." challenge page |
| Through Scrape.do, plain or `super=true` | 502 | the challenge needs a browser |
| Through Scrape.do, `render=true` | 200 | the full results page, 48 listings |

Pages are fetched through the [Scrape.do](https://scrape.do/?utm_source=github&utm_medium=readme&utm_campaign=avtonet-scraper) API with `render=true`: 5 credits per page, about 3 seconds each. You need a Scrape.do API token; the free plan includes 1,000 credits a month.

## Quick start

```python
from avtonet_scraper import AvtoNetScraper

scraper = AvtoNetScraper(token="YOUR_SCRAPEDO_TOKEN")  # or set SCRAPEDO_TOKEN

golfs = scraper.search("Volkswagen", "Golf", max_pages=3, price_max=20000, year_min=2015)
for car in golfs[:3]:
    print(car["title"], car["price_eur"], car["first_registration"], car["mileage_km"])

specs = scraper.get_listing(golfs[0]["id"])
print(specs["owners"], specs["inspection_valid_until"], specs["equipment_count"])
```

### Command line

```bash
export SCRAPEDO_TOKEN=your_token

avtonet-scraper search Volkswagen Golf --pages 3 --price-max 20000 -f csv -o golf.csv
avtonet-scraper listing -i golf.csv --limit 10 -f csv -o golf-specs.csv
```

`listing` reads the `url` (or `id`) column of the search CSV, so the commands chain.

### Output

Search row (from the fictional test page in [`tests/fixtures`](tests/fixtures/results_page.html)):

```json
{
  "id": "10000002",
  "title": "Examplewagen Golf 1.5 TSI",
  "price_eur": 21843,
  "old_price_eur": null,
  "financing_price_eur": 20400,
  "condition": "new",
  "first_registration": null,
  "mileage_km": null,
  "fuel": "bencinski motor",
  "gearbox": "avtomatski menjalnik",
  "engine_ccm": 1498,
  "power_kw": 110,
  "power_hp": 150,
  "promoted": false,
  "seller_type": "dealer",
  "dealer_id": "99999",
  "image_url": "https://images.avto.net/photo/10000002/1_160.jpg",
  "url": "https://www.avto.net/Ads/details.asp?id=10000002"
}
```

Listing columns: `id, title, price_eur, condition, first_registration, production_year, mileage_km, owners, inspection_valid_until, fuel, gearbox, engine_ccm, power_kw, power_hp, body_type, doors, color, interior, location, consumption_l_100km, emission_class, co2_g_km, equipment_count, equipment, url`.

## How it works

**The 80-field search URL.** The search form posts to `results.asp`, and a short URL such as `results.asp?znamka=Volkswagen&model=Golf` returns "error code 005". The site's own pagination links carry all 80 fields (`presort=3`, `tipsort=DESC`, `zaloga=10`, `stran=2`...). `search_url()` sends that full set, so page 2 is really page 2: 48 new listings, no overlap with page 1.

**Promoted cards.** Page 1 starts with paid "TOP PONUDBA" cards that match the search. They are returned once with `promoted: true`; pass `include_promoted=False` to drop them.

**Three price layouts.** A regular price; a discount with the old price next to the "AKCIJSKA CENA"; or a cash price plus a lower "CENA S FINANCIRANJEM" that only applies with dealer financing. They become `price_eur`, `old_price_eur` and `financing_price_eur`. "Pokličite za ceno!" (call for price) gives `null`.

**New cars.** New cars show "Starost: NOVO" instead of a registration year and mileage, so `condition` is `new` and those fields are `null`.

**Dealers.** A dealer card carries the dealer's logo from `/2004/logotipi/<id>.gif`; private sellers show a blank image. That gives `seller_type` and `dealer_id` without reading any contact data.

**Double encoding.** Pages are windows-1250. The rendered HTML sometimes arrives with UTF-8 bytes read as windows-1250 ("ÄŤ" for "č"); `fix_text()` reverses that before parsing.

## Limits

- **Render only.** Plain and `super` requests return 502 here; every page is a `render=true` call, 5 credits.
- **48 per page.** Use filters (price, year, mileage) to split very large makes.
- **Errors.** Non-200 responses raise `ScrapeError`. Server errors and 429s are retried twice; client errors are not.

## Responsible use

Avto.net's robots.txt allows crawling with a 10 second crawl delay, and the client waits 10 seconds between requests by default (`delay=`). Listings are posted by private people as well as dealers: the scraper skips names and phone numbers, and you should not try to collect them. Read Avto.net's terms for your use case. This is not legal advice.

## Development

```bash
git clone https://github.com/bugrahansss/avtonet-scraper
cd avtonet-scraper
pip install -e . pytest
pytest
```

The tests run offline against fictional fixtures.

## License

MIT

---

Built and tested with [Scrape.do](https://scrape.do/?utm_source=github&utm_medium=readme&utm_campaign=avtonet-scraper), December 2026.
